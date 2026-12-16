import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import type { HoursEntry } from "../api/types";
import { VerificationBadge } from "../components/badges";
import { Dialog } from "../components/Dialog";
import { useToast } from "../hooks/useToast";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  PageHeader,
  TextField,
} from "../components/ui";
import { formatDate, todayIso } from "../lib/format";
import { useFieldMessage } from "../hooks/useFieldMessage";
import * as v from "../lib/validation";
import { Icon } from "../components/Icon";

type Errors = Record<string, v.FieldError | string | null | undefined>;

/** Turn a server validation error into a field error (other errors become a form-level message). */
function serverErrors(err: unknown): Errors {
  if (err instanceof ApiError) return { [err.field ?? "_form"]: err.message };
  return { _form: String(err) };
}

function AddHoursDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const { t } = useTranslation();
  const msg = useFieldMessage();
  const qc = useQueryClient();
  const toast = useToast();
  const [form, setForm] = useState({ date: todayIso(), hours: "", org_name: "", note: "" });
  const [errors, setErrors] = useState<Errors>({});
  const check = (f = form): Errors => ({
    date: v.validate(f.date, v.pastDate),
    hours: v.validate(f.hours, v.hours),
    org_name: v.validate(f.org_name, v.required, v.maxLength(120)),
    note: v.validate(f.note, v.maxLength(500)),
  });
  const save = useMutation({
    mutationFn: () => api.add_manual_hours({ ...form, note: form.note || undefined }),
    onSuccess: () => {
      toast({ tone: "ok", title: t("hours.added") });
      ["hours", "dashboard", "goals"].forEach((k) => void qc.invalidateQueries({ queryKey: [k] }));
      setForm({ date: todayIso(), hours: "", org_name: "", note: "" });
      setErrors({});
      onOpenChange(false);
    },
    onError: (err) => setErrors(serverErrors(err)),
  });
  const update = (key: keyof typeof form, value: string) => {
    const next = { ...form, [key]: value };
    setForm(next);
    if (errors[key]) setErrors({ ...errors, [key]: check(next)[key] ?? null });
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const found = check();
    setErrors(found);
    if (Object.values(found).every((x) => !x)) save.mutate();
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("hours.addTitle")}>
      <form onSubmit={submit} noValidate className="space-y-4">
        <TextField
          label={t("hours.date")}
          type="date"
          max={todayIso()}
          value={form.date}
          error={msg(errors.date)}
          onChange={(e) => update("date", e.target.value)}
          onBlur={() => setErrors((x) => ({ ...x, date: check().date }))}
        />
        <TextField
          label={t("hours.hours")}
          inputMode="decimal"
          value={form.hours}
          error={msg(errors.hours)}
          onChange={(e) => update("hours", e.target.value)}
          onBlur={() => setErrors((x) => ({ ...x, hours: check().hours }))}
        />
        <TextField
          label={t("hours.organization")}
          placeholder={t("hours.orgPlaceholder")}
          value={form.org_name}
          error={msg(errors.org_name)}
          onChange={(e) => update("org_name", e.target.value)}
          onBlur={() => setErrors((x) => ({ ...x, org_name: check().org_name }))}
        />
        <TextField
          label={t("hours.note")}
          optional
          placeholder={t("hours.notePlaceholder")}
          value={form.note}
          error={msg(errors.note)}
          onChange={(e) => update("note", e.target.value)}
        />
        {errors._form && (
          <p role="alert" className="text-danger">
            {msg(errors._form)}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" disabled={save.isPending}>
            {t("common.save")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function CorrectDialog({ entry, onClose }: { entry: HoursEntry | null; onClose: () => void }) {
  const { t } = useTranslation();
  const msg = useFieldMessage();
  const qc = useQueryClient();
  const [hours, setHours] = useState("");
  const [note, setNote] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const save = useMutation({
    mutationFn: () => api.correct_hours(entry?.id ?? 0, { hours, note }),
    onSuccess: () => {
      ["hours", "dashboard", "goals"].forEach((k) => void qc.invalidateQueries({ queryKey: [k] }));
      setHours("");
      setNote("");
      onClose();
    },
    onError: (err) => setErrors(serverErrors(err)),
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const found = {
      hours: v.validate(hours, v.hours),
      note: v.validate(note, v.required, v.maxLength(500)),
    };
    setErrors(found);
    if (!found.hours && !found.note) save.mutate();
  };
  return (
    <Dialog
      open={entry !== null}
      onOpenChange={(o) => !o && onClose()}
      title={t("hours.correctTitle")}
      description={t("hours.correctHelp")}
    >
      <form onSubmit={submit} noValidate className="space-y-4">
        <TextField
          label={t("hours.hours")}
          inputMode="decimal"
          value={hours}
          error={msg(errors.hours)}
          onChange={(e) => setHours(e.target.value)}
        />
        <TextField
          label={t("hours.reason")}
          value={note}
          error={msg(errors.note)}
          onChange={(e) => setNote(e.target.value)}
        />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit">{t("common.save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}

function GoalDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const { t } = useTranslation();
  const msg = useFieldMessage();
  const qc = useQueryClient();
  const toast = useToast();
  const [form, setForm] = useState({ name: "", target_hours: "", due_date: "" });
  const [errors, setErrors] = useState<Errors>({});
  const save = useMutation({
    mutationFn: () => api.save_goal({ ...form, due_date: form.due_date || undefined }),
    onSuccess: () => {
      toast({ tone: "ok", title: t("hours.goalSaved") });
      ["goals", "dashboard"].forEach((k) => void qc.invalidateQueries({ queryKey: [k] }));
      setForm({ name: "", target_hours: "", due_date: "" });
      onOpenChange(false);
    },
    onError: (err) => setErrors(serverErrors(err)),
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const found = {
      name: v.validate(form.name, v.required, v.maxLength(120)),
      target_hours: v.validate(form.target_hours, v.goalHours),
      due_date: v.validate(form.due_date, v.futureDate),
    };
    setErrors(found);
    if (Object.values(found).every((x) => !x)) save.mutate();
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("hours.goalTitle")}>
      <form onSubmit={submit} noValidate className="space-y-4">
        <TextField
          label={t("hours.goalName")}
          value={form.name}
          error={msg(errors.name)}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
        />
        <TextField
          label={t("hours.goalTarget")}
          inputMode="decimal"
          value={form.target_hours}
          error={msg(errors.target_hours)}
          onChange={(e) => setForm({ ...form, target_hours: e.target.value })}
        />
        <TextField
          label={t("hours.goalDue")}
          optional
          type="date"
          value={form.due_date}
          error={msg(errors.due_date)}
          onChange={(e) => setForm({ ...form, due_date: e.target.value })}
        />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit">{t("common.save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}

/** Hours log: totals, verification badges, ledger status, manual entries, corrections and goals. */
/** Export the service letter PDF for a date range (both ends optional). */
function ServiceLetterDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const { t } = useTranslation();
  const msg = useFieldMessage();
  const toast = useToast();
  const [range, setRange] = useState({ date_from: "", date_to: "" });
  const [errors, setErrors] = useState<Errors>({});
  const save = useMutation({
    mutationFn: () =>
      api.export_service_letter({
        date_from: range.date_from || null,
        date_to: range.date_to || null,
      }),
    onSuccess: (r) => {
      if (r.cancelled) return;
      toast({ tone: "ok", title: t("hours.letterSaved", { path: r.path ?? "" }) });
      onOpenChange(false);
    },
    onError: (err) => setErrors(serverErrors(err)),
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const bad =
      range.date_from && range.date_to && range.date_from > range.date_to
        ? { date_to: { code: "RANGE_START_AFTER_END" } }
        : {};
    setErrors(bad);
    if (!Object.keys(bad).length) save.mutate();
  };
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("hours.letterTitle")}
      description={t("hours.letterHelp")}
    >
      <form onSubmit={submit} noValidate className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("reports.dateFrom")}
            type="date"
            value={range.date_from}
            error={msg(errors.date_from)}
            onChange={(e) => setRange({ ...range, date_from: e.target.value })}
          />
          <TextField
            label={t("reports.dateTo")}
            type="date"
            value={range.date_to}
            error={msg(errors.date_to)}
            onChange={(e) => setRange({ ...range, date_to: e.target.value })}
          />
        </div>
        {errors._form && (
          <p role="alert" className="text-sm font-medium text-danger">
            {msg(errors._form)}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" disabled={save.isPending}>
            {t("reports.exportPdf")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export default function Hours() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [letterOpen, setLetterOpen] = useState(false);
  const [goalOpen, setGoalOpen] = useState(false);
  const [correcting, setCorrecting] = useState<HoursEntry | null>(null);
  // The ledger is verified on every load, so refetching on each visit re-checks it.
  const hours = useQuery({
    queryKey: ["hours"],
    queryFn: () => api.list_hours(),
    refetchOnMount: "always",
  });
  const goals = useQuery({ queryKey: ["goals"], queryFn: () => api.get_goals() });
  const removeGoal = useMutation({
    mutationFn: (id: number) => api.delete_goal(id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["goals"] }),
  });

  if (hours.isLoading) return <Loading />;
  if (hours.error || !hours.data)
    return <ErrorState error={hours.error} onRetry={() => void hours.refetch()} />;
  const { entries, totals, ledger } = hours.data;

  return (
    <>
      <PageHeader
        title={t("hours.title")}
        actions={
          <>
            <Button variant="secondary" onClick={() => setLetterOpen(true)}>
              {t("hours.letter")}
            </Button>
            <Button onClick={() => setAdding(true)}>{t("hours.add")}</Button>
          </>
        }
      />
      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        {(
          [
            ["hours.total", totals.total],
            ["hours.verified", totals.verified],
            ["hours.selfReported", totals.self],
          ] as const
        ).map(([label, value]) => (
          <Card key={label} as="div" className="flex flex-col justify-between gap-2">
            <p className="text-sm text-muted">{t(label)}</p>
            <p className="text-3xl font-bold">{value}</p>
          </Card>
        ))}
      </div>
      {!ledger.ok && (
        <div
          role="alert"
          className="mb-6 flex items-center gap-2 rounded-lg border border-danger bg-danger-soft p-3 font-medium text-danger"
        >
          <Icon name="alert" className="h-4 w-4" />
          {t("hours.ledgerBroken", { id: ledger.broken_at_id })}
        </div>
      )}
      <div className="grid [&>*]:min-w-0 gap-6 xl:grid-cols-[1fr_18rem]">
        <Card aria-labelledby="entries-h">
          <h2 id="entries-h" className="mb-3 text-2xl">
            {t("hours.entries")}
          </h2>
          {entries.length === 0 ? (
            <EmptyState
              title={t("hours.empty")}
              action={<Button onClick={() => setAdding(true)}>{t("hours.add")}</Button>}
            />
          ) : (
            <div className="relative overflow-x-auto">
              <table className="w-full text-left text-sm [&_td]:px-2 [&_td]:py-2.5 [&_th]:px-2 [&_th]:py-2">
                <thead>
                  <tr className="border-b border-line text-xs font-semibold tracking-wide text-muted uppercase">
                    <th scope="col" className="py-2">
                      {t("hours.table.date")}
                    </th>
                    <th scope="col">{t("hours.table.org")}</th>
                    <th scope="col">{t("hours.table.what")}</th>
                    <th scope="col" className="text-right">
                      {t("hours.table.hours")}
                    </th>
                    <th scope="col">{t("hours.table.verification")}</th>
                    <th scope="col">
                      <span className="sr-only">{t("detail.actions")}</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {entries.map((e) => (
                    <tr key={e.id} className={e.superseded ? "text-muted line-through" : ""}>
                      <td className="py-2 pr-2 whitespace-nowrap">{formatDate(e.date)}</td>
                      <td className="pr-2">{e.org_name}</td>
                      <td className="pr-2">
                        {e.corrects_id && <Badge tone="warn">{t("hours.correction")}</Badge>}{" "}
                        {e.shift_title ?? e.note}
                        {e.superseded && (
                          <span className="sr-only"> ({t("hours.superseded")})</span>
                        )}
                      </td>
                      <td className="pr-2 text-right font-semibold">{e.hours}</td>
                      <td className="pr-2">
                        <VerificationBadge method={e.verification_method} />
                      </td>
                      <td className="text-right">
                        {!e.superseded && e.verification_method === "self" && (
                          <Button size="sm" variant="ghost" onClick={() => setCorrecting(e)}>
                            {t("hours.correct")}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
        <Card aria-labelledby="goals-h">
          <div className="mb-3 flex items-center justify-between">
            <h2 id="goals-h" className="text-2xl">
              {t("hours.goals")}
            </h2>
            <Button size="sm" variant="secondary" onClick={() => setGoalOpen(true)}>
              {t("hours.addGoal")}
            </Button>
          </div>
          {goals.data?.length ? (
            <ul className="space-y-4">
              {goals.data.map((g) => (
                <li key={g.id}>
                  <p className="font-medium">{g.name}</p>
                  <div
                    className="my-1 h-3 rounded-full bg-sunken"
                    role="progressbar"
                    aria-valuemin={0}
                    aria-valuemax={g.target_hours}
                    aria-valuenow={g.earned}
                    aria-label={g.name}
                  >
                    <div
                      className="h-3 rounded-full bg-accent"
                      style={{ width: `${g.percent}%` }}
                    />
                  </div>
                  <p className="text-sm text-muted">
                    {t("hours.goalProgress", { earned: g.earned, target: g.target_hours })}{" "}
                    {g.due_date && t("hours.goalDueOn", { date: formatDate(g.due_date) })}
                  </p>
                  <Button size="sm" variant="ghost" onClick={() => removeGoal.mutate(g.id)}>
                    {t("common.delete")}
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">{t("hours.noGoals")}</p>
          )}
        </Card>
      </div>
      <AddHoursDialog open={adding} onOpenChange={setAdding} />
      <ServiceLetterDialog open={letterOpen} onOpenChange={setLetterOpen} />
      <GoalDialog open={goalOpen} onOpenChange={setGoalOpen} />
      <CorrectDialog entry={correcting} onClose={() => setCorrecting(null)} />
    </>
  );
}
