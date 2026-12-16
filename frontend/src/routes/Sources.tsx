import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { CsvPreview, Source } from "../api/types";
import { SourceBadge, StatusBadge } from "../components/badges";
import { Dialog } from "../components/Dialog";
import { useToast } from "../hooks/useToast";
import { RepairPanel } from "./SourceRepair";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  PageHeader,
  SelectField,
  TextField,
} from "../components/ui";
import { useErrorToast } from "../hooks/useApp";
import { formatRelative } from "../lib/format";
import { useFieldMessage } from "../hooks/useFieldMessage";
import * as v from "../lib/validation";

const URL_TYPES = new Set(["signupgenius_web", "signupcom", "googleforms", "ical_feed"]);
const MAP_FIELDS = [
  "title",
  "date",
  "start_time",
  "end_time",
  "time_range",
  "location_text",
  "capacity",
  "filled",
  "org_name",
  "description",
  "min_age",
];

/**
 * Add a source. With `importAsEvent` it becomes "Import existing sheet" for organizers: the
 * sheet is synced right away and its shifts are grouped under the named event.
 */
export function AddSourceDialog({
  open,
  onOpenChange,
  importAsEvent = false,
  onImported,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  importAsEvent?: boolean;
  onImported?: (created: number) => void;
}) {
  const { t } = useTranslation();
  const msg = useFieldMessage();
  const qc = useQueryClient();
  const toast = useToast();
  const errorToast = useErrorToast();
  const types = useQuery({
    queryKey: ["connectorTypes"],
    queryFn: () => api.list_connector_types(),
  });
  const [type, setType] = useState("signupgenius_web");
  const [form, setForm] = useState({
    label: "",
    url: "",
    org_name: "",
    api_key: "",
    path: "",
    event_title: "",
  });
  const [preview, setPreview] = useState<CsvPreview | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Record<string, v.FieldError | string | null>>({});
  const selected = types.data?.find((x) => x.type === type);

  const reset = () => {
    setForm({ label: "", url: "", org_name: "", api_key: "", path: "", event_title: "" });
    setPreview(null);
    setMapping({});
    setErrors({});
  };
  const add = useMutation({
    mutationFn: () => {
      const config: Record<string, unknown> = { label: form.label, org_name: form.org_name };
      if (URL_TYPES.has(type)) config.url = form.url;
      if (type === "csv") Object.assign(config, { path: form.path, mapping });
      if (type === "signupgenius_api") config.api_key = form.api_key;
      if (importAsEvent) {
        config.event_title = form.event_title;
        return api
          .import_sheet(type, config)
          .then((r) => ({ src: r.source, created: r.sync.created }));
      }
      return api.add_source(type, config).then((src) => ({ src, created: -1 }));
    },
    onSuccess: ({ src, created }) => {
      void qc.invalidateQueries({ queryKey: ["sources"] });
      reset();
      onOpenChange(false);
      if (importAsEvent) {
        toast({ tone: "ok", title: t("org.importDone", { count: created }) });
        ["events", "orgDashboard"].forEach((k) => void qc.invalidateQueries({ queryKey: [k] }));
        onImported?.(created);
        return;
      }
      toast({ tone: "ok", title: t("sources.added") });
      void api.sync_source(src.id).catch(() => undefined);
    },
    onError: (err) =>
      err instanceof ApiError && err.field
        ? setErrors({ [err.field]: err.message })
        : errorToast(err),
  });
  const chooseCsv = async () => {
    try {
      const path = await api.pick_file("csv");
      if (!path) return;
      const p = await api.preview_csv(path);
      setForm((f) => ({ ...f, path }));
      setPreview(p);
      setMapping(p.suggested);
    } catch (err) {
      errorToast(err);
    }
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const found: Record<string, v.FieldError | null> = {
      label: v.validate(form.label, v.maxLength(120)),
    };
    if (URL_TYPES.has(type)) found.url = v.validate(form.url, v.required, v.httpsUrl);
    if (type === "signupgenius_api") found.api_key = v.validate(form.api_key, v.required);
    if (type === "csv" && !form.path) found.path = { code: "REQUIRED" };
    if (importAsEvent)
      found.event_title = v.validate(form.event_title, v.required, v.maxLength(160));
    setErrors(found);
    if (Object.values(found).every((x) => !x)) add.mutate();
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) reset();
        onOpenChange(o);
      }}
      title={importAsEvent ? t("org.importTitle") : t("sources.addTitle")}
      description={importAsEvent ? t("org.importHelp") : undefined}
    >
      <form onSubmit={submit} noValidate className="space-y-4">
        {importAsEvent && (
          <TextField
            label={t("org.eventName")}
            value={form.event_title}
            error={msg(errors.event_title)}
            onChange={(e) => setForm({ ...form, event_title: e.target.value })}
            required
          />
        )}
        <SelectField
          label={t("sources.type")}
          value={type}
          onChange={(e) => (setType(e.target.value), reset())}
        >
          {types.data
            ?.filter((c) => !importAsEvent || c.available)
            .map((c) => (
              <option key={c.type} value={c.type}>
                {c.label}
              </option>
            ))}
        </SelectField>
        {selected?.requires_browser && (
          <p className="text-sm text-muted">{t("sources.browserNote")}</p>
        )}
        {selected && !selected.available && (
          <p className="rounded border border-warn bg-warn-soft p-2 text-sm text-warn">
            {t("sources.apiUnavailable")}
          </p>
        )}
        <TextField
          label={t("sources.label")}
          optional
          help={t("sources.labelHelp")}
          value={form.label}
          error={msg(errors.label)}
          onChange={(e) => setForm({ ...form, label: e.target.value })}
        />
        {URL_TYPES.has(type) && (
          <TextField
            label={t("sources.url")}
            type="url"
            placeholder="https://"
            value={form.url}
            error={msg(errors.url)}
            onChange={(e) => setForm({ ...form, url: e.target.value })}
          />
        )}
        {type === "signupgenius_api" && (
          <TextField
            label={t("sources.apiKey")}
            type="password"
            autoComplete="off"
            help={t("sources.apiKeyHelp")}
            value={form.api_key}
            error={msg(errors.api_key)}
            onChange={(e) => setForm({ ...form, api_key: e.target.value })}
          />
        )}
        {type === "csv" && (
          <div className="space-y-3">
            <div>
              <Button variant="secondary" onClick={() => void chooseCsv()}>
                {t("sources.chooseFile")}
              </Button>
              {form.path && <span className="ml-2 text-sm">{form.path.split(/[\\/]/).pop()}</span>}
              {errors.path && <p className="text-sm text-danger">{msg(errors.path)}</p>}
            </div>
            {preview && (
              <fieldset className="space-y-2">
                <legend className="font-semibold">{t("sources.mapping")}</legend>
                <p className="text-sm text-muted">{t("sources.mappingHelp")}</p>
                {errors.mapping && <p className="text-sm text-danger">{msg(errors.mapping)}</p>}
                <div className="grid gap-2 sm:grid-cols-2">
                  {MAP_FIELDS.map((f) => (
                    <SelectField
                      key={f}
                      label={t(`sources.fields.${f}`)}
                      value={mapping[f] ?? ""}
                      onChange={(e) =>
                        setMapping((m) => ({
                          ...Object.fromEntries(Object.entries(m).filter(([k]) => k !== f)),
                          ...(e.target.value ? { [f]: e.target.value } : {}),
                        }))
                      }
                    >
                      <option value="">{t("sources.notMapped")}</option>
                      {preview.headers.map((h) => (
                        <option key={h} value={h}>
                          {h}
                        </option>
                      ))}
                    </SelectField>
                  ))}
                </div>
                <details className="text-sm">
                  <summary className="cursor-pointer">{t("sources.preview")}</summary>
                  <table className="mt-2 w-full text-left">
                    <thead>
                      <tr>
                        {preview.headers.map((h) => (
                          <th key={h} scope="col" className="pr-2">
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {preview.rows.map((r, i) => (
                        <tr key={i}>
                          {preview.headers.map((h) => (
                            <td key={h} className="pr-2">
                              {r[h]}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </details>
              </fieldset>
            )}
          </div>
        )}
        <TextField
          label={t("sources.orgName")}
          optional={type !== "csv"}
          value={form.org_name}
          error={msg(errors.org_name)}
          onChange={(e) => setForm({ ...form, org_name: e.target.value })}
        />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" disabled={add.isPending}>
            {t("sources.add")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function SourceRow({ source }: { source: Source }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const toast = useToast();
  const errorToast = useErrorToast();
  const [confirming, setConfirming] = useState(false);
  const health = useQuery({
    queryKey: ["sources", "health", source.id],
    queryFn: () => api.get_source_health(source.id),
    enabled: source.status !== "ok",
  });
  const remove = useMutation({
    mutationFn: () => api.remove_source(source.id),
    onSuccess: () => {
      toast({ tone: "info", title: t("sources.removed") });
      ["sources", "feed", "dashboard"].forEach((k) => void qc.invalidateQueries({ queryKey: [k] }));
    },
    onError: errorToast,
  });
  return (
    <Card as="li">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="mb-1 flex flex-wrap gap-2">
            <SourceBadge type={source.type} />
            {source.status !== "ok" && <StatusBadge status={source.status} />}
            {source.is_demo && <Badge>{t("sources.demo")}</Badge>}
          </div>
          <h2 className="text-xl">{source.label}</h2>
          <p className="text-sm text-muted">
            {source.last_sync_at
              ? t("sources.lastSync", { when: formatRelative(source.last_sync_at) })
              : t("sources.neverSynced")}
          </p>
          {source.last_error && <p className="mt-1 text-sm text-danger">{source.last_error}</p>}
          {health.data && (
            <p className="text-sm text-muted">
              {t("sources.selfTest", { message: health.data.self_test.message })}
            </p>
          )}
          {source.status === "needs_repair" && !source.is_demo && (
            <RepairPanel source={source} health={health.data} />
          )}
        </div>
        <div>
          <Button size="sm" variant="danger" onClick={() => setConfirming(true)}>
            {t("common.remove")}
          </Button>
        </div>
      </div>
      <Dialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t("common.remove")}
        description={t("sources.removeConfirm", { label: source.label })}
      >
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirming(false)}>
            {t("common.cancel")}
          </Button>
          <Button
            variant="danger"
            onClick={() => {
              setConfirming(false);
              remove.mutate();
            }}
          >
            {t("common.remove")}
          </Button>
        </div>
      </Dialog>
    </Card>
  );
}

const AUTO_SYNC_GAP_MS = 60_000;
let lastAutoSync = 0;

/** Sources: connected sites with health, add (with CSV column mapping), sync and remove. */
export default function Sources() {
  const { t } = useTranslation();
  const errorToast = useErrorToast();
  const [adding, setAdding] = useState(false);
  const qc = useQueryClient();
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["sources"],
    queryFn: () => api.list_sources(),
  });
  // Opening the screen syncs every source, at most once a minute so moving around the app
  // does not keep hitting outside sites (the polite fetcher still spaces requests per host).
  useEffect(() => {
    if (Date.now() - lastAutoSync < AUTO_SYNC_GAP_MS) return;
    lastAutoSync = Date.now();
    api
      .sync_all()
      .then(() => qc.invalidateQueries({ queryKey: ["sources"] }))
      .catch(errorToast);
  }, [qc, errorToast]);
  return (
    <>
      <PageHeader
        title={t("sources.title")}
        actions={
          <>
            <Button onClick={() => setAdding(true)}>{t("sources.add")}</Button>
          </>
        }
      />
      {isLoading ? (
        <Loading />
      ) : error ? (
        <ErrorState error={error} onRetry={() => void refetch()} />
      ) : !data?.length ? (
        <EmptyState
          title={t("sources.empty")}
          action={<Button onClick={() => setAdding(true)}>{t("sources.add")}</Button>}
        />
      ) : (
        <ul className="space-y-3">
          {data.map((s) => (
            <SourceRow key={s.id} source={s} />
          ))}
        </ul>
      )}
      <AddSourceDialog open={adding} onOpenChange={setAdding} />
    </>
  );
}
