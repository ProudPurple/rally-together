/**
 * Browser mock for reports. It returns fixed, fictional numbers shaped exactly like the
 * Python report runner's output, so the builder, chart and presets can be built and tested
 * without Python. The real calculations live in backend/services/reports.py.
 */
import type {
  Envelope,
  RallyBridge,
  ReportPreset,
  ReportResult,
  ReportSpec,
  ReportSpecInput,
  ReportType,
} from "./types";

const ok = <T>(data: T): Envelope<T> => ({ ok: true, data });
const fail = <T>(code: string, message: string, field: string | null = null): Envelope<T> => ({
  ok: false,
  error: { code, message, field },
});

const CATALOG: ReportType[] = [
  {
    type: "hours_summary",
    title: "Hours summary",
    modes: ["volunteer", "organizer"],
    group_by: ["month", "organization", "category", "person"],
    metrics: ["total_hours", "verified_hours", "entries"],
    scoped: true,
    default_group: "month",
    default_metric: "total_hours",
  },
  {
    type: "participation",
    title: "Participation",
    modes: ["organizer"],
    group_by: ["event", "shift", "person"],
    metrics: ["signups", "attended", "no_shows", "attendance_rate", "no_show_rate"],
    scoped: false,
    default_group: "event",
    default_metric: "attendance_rate",
  },
  {
    type: "fill_rate",
    title: "Fill rate",
    modes: ["organizer"],
    group_by: ["event", "weekday", "time_of_day"],
    metrics: ["capacity", "filled", "fill_rate"],
    scoped: false,
    default_group: "event",
    default_metric: "fill_rate",
  },
  {
    type: "reliability",
    title: "Volunteer reliability",
    modes: ["organizer"],
    group_by: ["person"],
    metrics: ["signups", "attended", "reliability"],
    scoped: false,
    default_group: "person",
    default_metric: "reliability",
  },
  {
    type: "sources",
    title: "Opportunity sources",
    modes: ["volunteer"],
    group_by: ["source", "category"],
    metrics: ["openings_found", "signed_up"],
    scoped: true,
    default_group: "source",
    default_metric: "openings_found",
  },
];

const GROUP_LABELS: Record<string, string[]> = {
  month: ["Sep 2026", "Oct 2026", "Nov 2026", "Dec 2026"],
  organization: ["Lakeside Literacy Project", "Maple Street Food Bank", "Riverbend Animal Rescue"],
  category: ["Education", "Food security", "Animal care"],
  person: ["Avery Ashford", "Blake Dunmore", "Cameron Hollis", "Dakota Juniper", "Jamie Rivera"],
  event: ["Winter Coat & Food Drive", "Adoption Fair", "Book Sort", "Reading Buddies"],
  shift: ["Book Sort, Nov 7 09:00", "Adoption Fair, Nov 14 10:00", "Reading Buddies, Nov 21 15:00"],
  weekday: ["Monday", "Wednesday", "Saturday"],
  time_of_day: ["Morning", "Afternoon", "Evening"],
  source: ["Maple Street Food Bank", "Riverbend volunteer sheet", "Lakeside Literacy calendar"],
};
const GROUP_TITLE: Record<string, string> = {
  month: "Month",
  organization: "Organization",
  category: "Category",
  person: "Person",
  event: "Event",
  shift: "Shift",
  weekday: "Weekday",
  time_of_day: "Time of day",
  source: "Source",
};

/** Deterministic fictional base numbers per row. */
function values(type: string, i: number): Record<string, number | null> {
  const n = 7 + ((i * 5) % 9);
  switch (type) {
    case "hours_summary":
      return { total_hours: n + 0.5, verified_hours: n - 1, entries: 2 + (i % 3) };
    case "participation": {
      const noShows = i % 3;
      const attended = n + 10;
      return {
        signups: attended + noShows,
        attended,
        no_shows: noShows,
        attendance_rate: Math.round((attended / (attended + noShows)) * 100) / 100,
        no_show_rate: Math.round((noShows / (attended + noShows)) * 100) / 100,
      };
    }
    case "fill_rate": {
      const capacity = 20 + i * 6;
      const filled = Math.min(capacity, n + 8);
      return { capacity, filled, fill_rate: Math.round((filled / capacity) * 100) / 100 };
    }
    case "reliability":
      return {
        signups: n,
        attended: n - (i % 2),
        reliability: Math.round(((n - (i % 2)) / n) * 100) / 100,
      };
    default:
      return { openings_found: n * 2, signed_up: i + 1 };
  }
}

function normalize(input: ReportSpecInput): ReportSpec | Envelope<never> {
  const kind = CATALOG.find((c) => c.type === input.type);
  if (!kind) return fail("INVALID_CHOICE", "Choose a report type.", "type");
  const group = input.group_by || kind.default_group;
  if (!kind.group_by.includes(group))
    return fail("INVALID_CHOICE", `${kind.title} can't be grouped that way.`, "group_by");
  const metric = input.metric || kind.default_metric;
  if (!kind.metrics.includes(metric))
    return fail("INVALID_CHOICE", `${kind.title} doesn't measure that.`, "metric");
  const rateMetric = metric.endsWith("rate") || metric === "reliability";
  if (input.chart === "pie" && rateMetric)
    return fail("INVALID_CHOICE", "A pie chart needs a count or total, not a rate.", "chart");
  const f = input.filters ?? {};
  if (f.date_from && f.date_to && f.date_from > f.date_to)
    return fail("RANGE_START_AFTER_END", "The start date must be before the end date.", "date_to");
  return {
    type: kind.type,
    group_by: group,
    metric,
    chart: input.chart ?? "bar",
    scope: kind.scoped ? (input.scope ?? "me") : "all",
    filters: {
      date_from: f.date_from || null,
      date_to: f.date_to || null,
      org_ids: [...(f.org_ids ?? [])].sort(),
      categories: [...(f.categories ?? [])].sort(),
      people: [...(f.people ?? [])].sort(),
    },
  };
}

function isError(x: ReportSpec | Envelope<never>): x is Envelope<never> {
  return "ok" in x;
}

function run(spec: ReportSpec): ReportResult {
  const kind = CATALOG.find((c) => c.type === spec.type) as ReportType;
  const empty = spec.filters.date_to !== null && spec.filters.date_to < "2020-01-01";
  const labels = empty ? [] : (GROUP_LABELS[spec.group_by] ?? []);
  const rows = labels.map((label, i) => ({
    key: label.toLowerCase(),
    label,
    values: values(spec.type, i),
  }));
  const rates = kind.metrics.filter((m) => m.endsWith("rate") || m === "reliability");
  const totals: Record<string, number | null> = {};
  kind.metrics.forEach((m) => {
    const list = rows.map((r) => r.values[m] ?? 0);
    totals[m] =
      list.length === 0
        ? rates.includes(m)
          ? null
          : 0
        : rates.includes(m)
          ? Math.round((list.reduce((a, b) => a + b, 0) / list.length) * 100) / 100
          : list.reduce((a, b) => a + b, 0);
  });
  const lines = [
    spec.filters.date_from || spec.filters.date_to
      ? `Dates: ${spec.filters.date_from ?? "any"} to ${spec.filters.date_to ?? "any"}`
      : "Dates: all",
  ];
  if (kind.scoped) lines.push(`Scope: ${spec.scope === "me" ? "my records" : "everyone"}`);
  return {
    spec,
    title: kind.title,
    group_label: GROUP_TITLE[spec.group_by] ?? spec.group_by,
    metrics: kind.metrics,
    rates,
    rows,
    totals,
    filters_text: lines,
    generated_at: new Date().toISOString(),
  };
}

let presets: ReportPreset[] = [
  {
    id: 1,
    name: "Fall hours by organization",
    spec: normalize({
      type: "hours_summary",
      group_by: "organization",
      metric: "total_hours",
      chart: "bar",
      scope: "me",
      filters: { date_from: "2026-08-01", date_to: "2026-12-31" },
    }) as ReportSpec,
  },
  {
    id: 2,
    name: "No-show rate by event",
    spec: normalize({
      type: "participation",
      group_by: "event",
      metric: "no_show_rate",
    }) as ReportSpec,
  },
];
let nextId = 3;

/** Reports half of the mock bridge. */
export const reportsMock: Pick<
  RallyBridge,
  | "report_catalog"
  | "run_report"
  | "list_report_presets"
  | "save_report_preset"
  | "delete_report_preset"
  | "export_report"
  | "export_service_letter"
> = {
  report_catalog: async () => ok(CATALOG),
  run_report: async (input) => {
    const spec = normalize(input);
    return isError(spec) ? spec : ok(run(spec));
  },
  list_report_presets: async () => ok([...presets].sort((a, b) => a.name.localeCompare(b.name))),
  save_report_preset: async (name, input, presetId) => {
    if (!name.trim()) return fail("REQUIRED", "Preset name is required.", "name");
    if (name.length > 120) return fail("TOO_LONG", "Preset name is too long.", "name");
    const spec = normalize(input);
    if (isError(spec)) return spec;
    const existing =
      presets.find((p) => p.id === presetId) ?? presets.find((p) => p.name === name.trim());
    if (existing) {
      existing.name = name.trim();
      existing.spec = spec;
      return ok(existing);
    }
    const preset = { id: nextId++, name: name.trim(), spec };
    presets.push(preset);
    return ok(preset);
  },
  delete_report_preset: async (id) => {
    presets = presets.filter((p) => p.id !== id);
    return ok(null);
  },
  export_report: async (input, fmt) => {
    const spec = normalize(input);
    if (isError(spec)) return spec;
    return ok({ path: `Downloads/rally-${spec.type.replace("_", "-")}.${fmt}`, cancelled: false });
  },
  export_service_letter: async (f = {}) => {
    if (f.date_from && f.date_to && f.date_from > f.date_to)
      return fail(
        "RANGE_START_AFTER_END",
        "The start date must be before the end date.",
        "date_to",
      );
    return ok({ path: "Downloads/rally-service-letter.pdf", cancelled: false });
  },
};
