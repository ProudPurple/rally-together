import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, ApiError } from "../api/client";
import type { ChartKind, ReportResult, ReportSpec, ReportType } from "../api/types";
import { Icon } from "../components/Icon";
import {
  Button,
  Card,
  ErrorState,
  Loading,
  PageHeader,
  SelectField,
  TextField,
} from "../components/ui";
import { useAppState } from "../hooks/useApp";
import { useToast } from "../hooks/useToast";
import { formatRelative } from "../lib/format";

const CHARTS: ChartKind[] = ["bar", "line", "pie", "table"];
// Validated categorical order, written out in full so Tailwind keeps every theme variable.
const SERIES = [
  "var(--color-series-1)",
  "var(--color-series-2)",
  "var(--color-series-3)",
  "var(--color-series-4)",
  "var(--color-series-5)",
  "var(--color-series-6)",
  "var(--color-series-7)",
  "var(--color-series-8)",
];
const SLICES = SERIES.length; // the rest fold into "Other"

const blankFilters = (): ReportSpec["filters"] => ({
  date_from: null,
  date_to: null,
  org_ids: [],
  categories: [],
  people: [],
});

function specFor(kind: ReportType, scope: ReportSpec["scope"] = "me"): ReportSpec {
  return {
    type: kind.type,
    group_by: kind.default_group,
    metric: kind.default_metric,
    chart: "bar",
    scope,
    filters: blankFilters(),
  };
}

/** Rates are stored as 0-1 and shown as percentages; counts and hours as plain numbers. */
function useFormat(result: ReportResult | undefined) {
  return (metric: string, value: number | null | undefined): string => {
    if (value === null || value === undefined) return "-";
    return result?.rates.includes(metric) ? `${Math.round(value * 100)}%` : String(value);
  };
}

function ReportChart({ result }: { result: ReportResult }) {
  const { t } = useTranslation();
  const { metric, chart } = result.spec;
  const isRate = result.rates.includes(metric);
  const points = result.rows
    .filter((r) => r.values[metric] !== null && r.values[metric] !== undefined)
    .map((r) => ({
      label: r.label,
      value: isRate ? Math.round((r.values[metric] ?? 0) * 100) : (r.values[metric] ?? 0),
    }));
  if (chart === "table" || points.length === 0) return null;
  const name = t(`reports.metricName.${metric}`);
  const tick = { fill: "var(--color-muted)", fontSize: 12 };
  const tooltip = (
    <Tooltip
      cursor={{ fill: "var(--color-sunken)" }}
      formatter={(v, slice) => [
        isRate ? `${String(v)}%` : String(v),
        chart === "pie" ? `${String(slice)}, ${name.toLowerCase()}` : name,
      ]}
      contentStyle={{
        background: "var(--color-surface)",
        border: "1px solid var(--color-line)",
        borderRadius: 12,
        color: "var(--color-ink)",
      }}
      labelStyle={{ color: "var(--color-ink)", fontWeight: 600 }}
    />
  );
  const axes = (
    <>
      <CartesianGrid vertical={false} stroke="var(--color-line)" />
      <XAxis
        dataKey="label"
        tick={tick}
        tickLine={false}
        axisLine={{ stroke: "var(--color-line)" }}
        interval={0}
        angle={points.length > 4 ? -25 : 0}
        textAnchor={points.length > 4 ? "end" : "middle"}
        height={points.length > 4 ? 70 : 30}
      />
      <YAxis
        tick={tick}
        tickLine={false}
        axisLine={false}
        width={44}
        allowDecimals={!isRate}
        tickFormatter={(v: number) => (isRate ? `${v}%` : String(v))}
      />
    </>
  );
  let body;
  if (chart === "pie") {
    const sorted = [...points].sort((a, b) => b.value - a.value);
    const slices =
      sorted.length > SLICES
        ? [
            ...sorted.slice(0, SLICES - 1),
            {
              label: t("reports.other"),
              value: sorted.slice(SLICES - 1).reduce((a, p) => a + p.value, 0),
            },
          ]
        : sorted;
    body = (
      <PieChart>
        <Pie
          data={slices}
          dataKey="value"
          nameKey="label"
          innerRadius="45%"
          outerRadius="80%"
          stroke="var(--color-surface)"
          strokeWidth={2}
          isAnimationActive={false}
        >
          {slices.map((s, i) => (
            <Cell key={s.label} fill={SERIES[i]} />
          ))}
        </Pie>
        {tooltip}
        <Legend
          layout="vertical"
          align="right"
          verticalAlign="middle"
          formatter={(value: string) => <span style={{ color: "var(--color-ink)" }}>{value}</span>}
        />
      </PieChart>
    );
  } else if (chart === "line") {
    body = (
      <LineChart data={points} margin={{ top: 12, right: 16, left: 0, bottom: 0 }}>
        {axes}
        {tooltip}
        <Line
          dataKey="value"
          name={name}
          stroke="var(--color-series-1)"
          strokeWidth={2}
          dot={{
            r: 4,
            fill: "var(--color-series-1)",
            stroke: "var(--color-surface)",
            strokeWidth: 2,
          }}
          activeDot={{ r: 6 }}
          isAnimationActive={false}
        />
      </LineChart>
    );
  } else {
    body = (
      <BarChart
        data={points}
        margin={{ top: 12, right: 16, left: 0, bottom: 0 }}
        barCategoryGap="30%"
      >
        {axes}
        {tooltip}
        <Bar
          dataKey="value"
          name={name}
          fill="var(--color-series-1)"
          radius={[4, 4, 0, 0]}
          maxBarSize={56}
          isAnimationActive={false}
        />
      </BarChart>
    );
  }
  return (
    <figure
      role="img"
      aria-label={t("reports.chartLabel", {
        metric: name,
        group: t(`reports.group.${result.spec.group_by}`).toLowerCase(),
        chart: t(`reports.charts.${chart}`).toLowerCase(),
      })}
      className="mb-6 h-80 w-full"
    >
      <ResponsiveContainer width="100%" height="100%">
        {body}
      </ResponsiveContainer>
    </figure>
  );
}

function ReportTable({ result }: { result: ReportResult }) {
  const { t } = useTranslation();
  const fmt = useFormat(result);
  if (result.rows.length === 0) return <p className="text-muted">{t("reports.noRows")}</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-line text-xs font-semibold tracking-wide text-muted uppercase">
            <th scope="col" className="py-2 pr-4">
              {t(`reports.group.${result.spec.group_by}`)}
            </th>
            {result.metrics.map((m) => (
              <th key={m} scope="col" className="px-3 py-2 text-right">
                {t(`reports.metricName.${m}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {result.rows.map((r) => (
            <tr key={r.key}>
              <th scope="row" className="py-2.5 pr-4 font-medium">
                {r.label}
              </th>
              {result.metrics.map((m) => (
                <td
                  key={m}
                  className={`px-3 text-right tabular-nums ${m === result.spec.metric ? "font-semibold" : ""}`}
                >
                  {fmt(m, r.values[m])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr className="border-t-2 border-ink font-semibold">
            <th scope="row" className="py-2.5 pr-4">
              {t("reports.total")}
            </th>
            {result.metrics.map((m) => (
              <td key={m} className="px-3 text-right tabular-nums">
                {fmt(m, result.totals[m])}
              </td>
            ))}
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

function Presets({
  onLoad,
  current,
}: {
  onLoad: (spec: ReportSpec, id: number, name: string) => void;
  current: number | null;
}) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const toast = useToast();
  const presets = useQuery({
    queryKey: ["reportPresets"],
    queryFn: () => api.list_report_presets(),
  });
  const remove = useMutation({
    mutationFn: (id: number) => api.delete_report_preset(id),
    onSuccess: () => {
      toast({ tone: "info", title: t("reports.presetDeleted") });
      void qc.invalidateQueries({ queryKey: ["reportPresets"] });
    },
  });
  return (
    <Card aria-labelledby="presets-h">
      <h2 id="presets-h" className="mb-3 text-2xl">
        {t("reports.presets")}
      </h2>
      {presets.data?.length ? (
        <ul className="space-y-1">
          {presets.data.map((p) => (
            <li key={p.id} className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => onLoad(p.spec, p.id, p.name)}
                aria-label={t("reports.loadPreset", { name: p.name })}
                aria-current={current === p.id ? "true" : undefined}
                className={`flex-1 rounded-md px-3 py-2 text-left text-sm font-medium hover:bg-sunken ${
                  current === p.id ? "bg-accent text-accent-ink hover:bg-accent" : "text-ink"
                }`}
              >
                {p.name}
              </button>
              <button
                type="button"
                onClick={() => remove.mutate(p.id)}
                aria-label={t("reports.deletePreset", { name: p.name })}
                className="grid h-8 w-8 place-items-center rounded-full text-muted hover:bg-sunken hover:text-danger"
              >
                <Icon name="close" className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">{t("reports.noPresets")}</p>
      )}
    </Card>
  );
}

/** Report builder: choose type, grouping, measure, filters and chart; preview live; save or export. */
export default function Reports() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const toast = useToast();
  const app = useAppState();
  const mode = app.data?.mode ?? "volunteer";
  const catalog = useQuery({ queryKey: ["reportCatalog"], queryFn: () => api.report_catalog() });
  const orgs = useQuery({ queryKey: ["orgs"], queryFn: () => api.list_orgs() });
  const kinds = (catalog.data ?? []).filter((k) => k.modes.includes(mode));
  const [draft, setDraft] = useState<ReportSpec | null>(null);
  const [presetId, setPresetId] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [nameError, setNameError] = useState<string | null>(null);
  const first = kinds[0];
  const spec: ReportSpec | null =
    draft ?? (first ? specFor(first, mode === "organizer" ? "all" : "me") : null);
  const kind = kinds.find((k) => k.type === spec?.type);
  const isRate = (m: string) => m.endsWith("rate") || m === "reliability";

  const result = useQuery({
    queryKey: ["report", spec],
    queryFn: () => api.run_report(spec as ReportSpec),
    enabled: spec !== null,
    placeholderData: keepPreviousData,
    retry: false,
  });
  const fieldError = (field: string) =>
    result.error instanceof ApiError && result.error.field === field
      ? result.error.message
      : undefined;

  const change = (patch: Partial<ReportSpec>) => {
    if (!spec) return;
    const next = { ...spec, ...patch };
    if (next.chart === "pie" && isRate(next.metric)) next.chart = "bar";
    setDraft(next);
  };
  const changeFilter = (patch: Partial<ReportSpec["filters"]>) =>
    spec && setDraft({ ...spec, filters: { ...spec.filters, ...patch } });

  const save = useMutation({
    mutationFn: () => api.save_report_preset(name, spec as ReportSpec, presetId),
    onSuccess: (p) => {
      toast({ tone: "ok", title: t("reports.presetSaved") });
      setPresetId(p.id);
      void qc.invalidateQueries({ queryKey: ["reportPresets"] });
    },
    onError: (err) => setNameError(err instanceof ApiError ? err.message : String(err)),
  });
  const exportAs = useMutation({
    mutationFn: (fmt: "csv" | "pdf") => api.export_report(spec as ReportSpec, fmt),
    onSuccess: (r) => {
      if (!r.cancelled && r.path)
        toast({ tone: "ok", title: t("reports.exported", { path: r.path }) });
    },
    onError: (err) =>
      toast({ tone: "error", title: err instanceof Error ? err.message : String(err) }),
  });
  const submitPreset = (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setNameError(t("errors.REQUIRED"));
      return;
    }
    setNameError(null);
    save.mutate();
  };

  if (catalog.isLoading || app.isLoading) return <Loading />;
  if (catalog.error || !spec || !kind)
    return <ErrorState error={catalog.error} onRetry={() => void catalog.refetch()} />;

  return (
    <>
      <PageHeader
        title={t("reports.title")}
        actions={
          <>
            <Button
              variant="secondary"
              onClick={() => exportAs.mutate("csv")}
              disabled={exportAs.isPending || !result.data}
            >
              {t("reports.exportCsv")}
            </Button>
            <Button
              onClick={() => exportAs.mutate("pdf")}
              disabled={exportAs.isPending || !result.data}
            >
              {t("reports.exportPdf")}
            </Button>
          </>
        }
      />
      <p className="-mt-4 mb-6 text-muted">{t("reports.subtitle")}</p>
      <div className="grid gap-6 xl:grid-cols-[20rem_1fr]">
        <div className="space-y-6">
          <Card aria-labelledby="builder-h">
            <h2 id="builder-h" className="mb-3 text-2xl">
              {t("reports.builder")}
            </h2>
            <div className="space-y-4">
              <SelectField
                label={t("reports.type")}
                value={spec.type}
                onChange={(e) => {
                  const next = kinds.find((k) => k.type === e.target.value);
                  if (next) setDraft(specFor(next, spec.scope));
                  setPresetId(null);
                }}
              >
                {kinds.map((k) => (
                  <option key={k.type} value={k.type}>
                    {t(`reports.types.${k.type}`)}
                  </option>
                ))}
              </SelectField>
              <SelectField
                label={t("reports.groupBy")}
                value={spec.group_by}
                error={fieldError("group_by")}
                onChange={(e) => change({ group_by: e.target.value })}
              >
                {kind.group_by.map((g) => (
                  <option key={g} value={g}>
                    {t(`reports.group.${g}`)}
                  </option>
                ))}
              </SelectField>
              <SelectField
                label={t("reports.metric")}
                value={spec.metric}
                error={fieldError("metric")}
                onChange={(e) => change({ metric: e.target.value })}
              >
                {kind.metrics.map((m) => (
                  <option key={m} value={m}>
                    {t(`reports.metricName.${m}`)}
                  </option>
                ))}
              </SelectField>
              <fieldset>
                <legend className="mb-1.5 font-medium text-ink">{t("reports.chart")}</legend>
                <div className="flex flex-wrap gap-1.5">
                  {CHARTS.map((c) => {
                    const blocked = c === "pie" && isRate(spec.metric);
                    return (
                      <button
                        key={c}
                        type="button"
                        aria-pressed={spec.chart === c}
                        disabled={blocked}
                        title={blocked ? t("reports.pieRate") : undefined}
                        onClick={() => change({ chart: c })}
                        className={`rounded-md border px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50 ${
                          spec.chart === c
                            ? "border-accent bg-accent text-accent-ink"
                            : "border-line bg-surface text-ink hover:bg-sunken"
                        }`}
                      >
                        {t(`reports.charts.${c}`)}
                      </button>
                    );
                  })}
                </div>
                {isRate(spec.metric) && (
                  <p className="mt-1.5 text-xs text-muted">{t("reports.pieRate")}</p>
                )}
              </fieldset>
              {kind.scoped && (
                <SelectField
                  label={t("reports.scope")}
                  value={spec.scope}
                  onChange={(e) => change({ scope: e.target.value as ReportSpec["scope"] })}
                >
                  <option value="me">{t("reports.scope_me")}</option>
                  <option value="all">{t("reports.scope_all")}</option>
                </SelectField>
              )}
              <div className="grid gap-4">
                <TextField
                  label={t("reports.dateFrom")}
                  type="date"
                  value={spec.filters.date_from ?? ""}
                  error={fieldError("date_from")}
                  onChange={(e) => changeFilter({ date_from: e.target.value || null })}
                />
                <TextField
                  label={t("reports.dateTo")}
                  type="date"
                  value={spec.filters.date_to ?? ""}
                  error={fieldError("date_to")}
                  onChange={(e) => changeFilter({ date_to: e.target.value || null })}
                />
              </div>
              <SelectField
                label={t("reports.organizations")}
                value={String(spec.filters.org_ids[0] ?? "")}
                onChange={(e) =>
                  changeFilter({ org_ids: e.target.value ? [Number(e.target.value)] : [] })
                }
              >
                <option value="">{t("reports.allOrgs")}</option>
                {orgs.data?.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.name}
                  </option>
                ))}
              </SelectField>
            </div>
            <form
              onSubmit={submitPreset}
              noValidate
              className="mt-6 space-y-3 border-t border-line pt-4"
            >
              <TextField
                label={t("reports.presetName")}
                value={name}
                error={nameError ?? undefined}
                maxLength={120}
                onChange={(e) => setName(e.target.value)}
              />
              <Button type="submit" variant="secondary" disabled={save.isPending}>
                {t("reports.savePreset")}
              </Button>
            </form>
          </Card>
          <Presets
            current={presetId}
            onLoad={(s, id, n) => {
              setDraft(s);
              setPresetId(id);
              setName(n);
              setNameError(null);
            }}
          />
        </div>
        <Card aria-labelledby="preview-h">
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="preview-h" className="text-2xl">
              {t(`reports.metricName.${spec.metric}`)}{" "}
              <span className="text-muted">
                / {t(`reports.group.${spec.group_by}`).toLowerCase()}
              </span>
            </h2>
            {result.data && (
              <p className="text-sm text-muted">
                {t("reports.generated", { time: formatRelative(result.data.generated_at) })}
              </p>
            )}
          </div>
          {result.isLoading ? (
            <Loading />
          ) : result.error && !(result.error instanceof ApiError && result.error.field) ? (
            <ErrorState error={result.error} onRetry={() => void result.refetch()} />
          ) : result.data ? (
            <div aria-live="polite">
              <ul className="mb-4 flex flex-wrap gap-2 text-xs text-muted">
                {result.data.filters_text.map((line) => (
                  <li key={line} className="rounded-md bg-sunken px-2.5 py-1">
                    {line}
                  </li>
                ))}
              </ul>
              <ReportChart result={result.data} />
              <ReportTable result={result.data} />
            </div>
          ) : null}
        </Card>
      </div>
    </>
  );
}
