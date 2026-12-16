/**
 * In-browser fake backend so the UI runs with `npm run dev` and no Python.
 * It mirrors the demo story (three fictional nonprofits, a volunteer with 23 verified
 * hours toward 40) closely enough to build and test every screen. Change it together
 * with backend/api.py and types.ts.
 */
import { emit } from "./events";
import type {
  AlertItem,
  AppState,
  Envelope,
  Goal,
  HoursEntry,
  MySignup,
  OpportunityCard,
  Profile,
  RallyBridge,
  Settings,
  ShiftBrief,
  ShiftView,
  Source,
} from "./types";
import { helpMock } from "./mockHelp";
import { reportsMock } from "./mockReports";
import { mockAtRisk, mockEvents, mockRoster, organizerMock } from "./mockOrganizer";

const HOUR = 3_600_000;
const DAY = 24 * HOUR;

const ok = <T>(data: T): Envelope<T> => ({ ok: true, data });
const fail = <T>(
  code: string,
  message: string,
  field: string | null = null,
  details?: Record<string, unknown>,
): Envelope<T> => ({
  ok: false,
  error: { code, message, field, ...(details ? { details } : {}) },
});

interface MockOpp {
  id: number;
  title: string;
  description: string;
  org_id: number;
  category: string;
  tags: string[];
  location_text: string;
  min_age: number | null;
  source: number;
}
interface MockShift {
  id: number;
  opp: number;
  start: number;
  end: number;
  capacity: number;
  filled: number;
}

const ORGS = ["Maple Street Food Bank", "Riverbend Animal Rescue", "Lakeside Literacy Project"];
const SOURCES: Source[] = [
  ["signupgenius_web", "Maple Street Food Bank"],
  ["csv", "Riverbend volunteer sheet"],
  ["ical_feed", "Lakeside Literacy calendar"],
].map(([type, label], i) => ({
  id: i + 1,
  type: type ?? "",
  label: label ?? "",
  config: { demo: true },
  status: "ok",
  fail_count: 0,
  last_error: null,
  last_sync_at: new Date(Date.now() - 12 * 60_000).toISOString(),
  last_success_at: new Date(Date.now() - 12 * 60_000).toISOString(),
  is_demo: true,
}));

const OPPS: MockOpp[] = [
  [
    0,
    "Saturday Pantry Distribution",
    "Hand out groceries to families.",
    "Food security",
    ["food", "people"],
    14,
  ],
  [
    0,
    "Winter Coat & Food Drive",
    "Sort donated coats and cans.",
    "Food security",
    ["food", "sorting"],
    12,
  ],
  [
    0,
    "Mobile Pantry Route",
    "Load and staff the mobile pantry truck.",
    "Food security",
    ["food", "outdoor"],
    16,
  ],
  [
    1,
    "Dog Walking Mornings",
    "Walk shelter dogs on the river trail.",
    "Animal care",
    ["animals", "outdoor"],
    14,
  ],
  [
    1,
    "Adoption Fair",
    "Greet families and help with adoptions.",
    "Animal care",
    ["animals", "people", "events"],
    13,
  ],
  [
    1,
    "Kitten Socializing",
    "Play with kittens so they are ready for homes.",
    "Animal care",
    ["animals"],
    12,
  ],
  [
    2,
    "Reading Buddies",
    "Read one-on-one with early readers.",
    "Education",
    ["literacy", "kids", "tutoring"],
    14,
  ],
  [2, "Book Sort", "Sort and shelve donated books.", "Education", ["literacy", "sorting"], null],
  [
    2,
    "Homework Help Night",
    "Help middle schoolers with homework.",
    "Education",
    ["tutoring", "kids"],
    15,
  ],
].map(([org, title, description, category, tags, min_age], i) => ({
  id: i + 1,
  org_id: (org as number) + 1,
  title: title as string,
  description: description as string,
  category: category as string,
  tags: tags as string[],
  min_age: min_age as number | null,
  location_text:
    ["412 Maple Street Warehouse", "88 Riverbend Road Shelter", "Lakeside Community Library"][
      org as number
    ] ?? "",
  source: (org as number) + 1,
}));

function startOfToday(): number {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d.getTime();
}

function buildShifts(): MockShift[] {
  const today = startOfToday();
  const slots: [number, number][] = [
    [9, 12],
    [13, 16],
    [17, 19.5],
  ];
  const out: MockShift[] = [];
  let id = 1;
  OPPS.forEach((opp, i) => {
    for (let n = 0; n < 5; n++) {
      const day = today + ((i * 3 + n * 4) % 30) * DAY + (n < 1 ? -20 * DAY : 2 * DAY);
      const [a, b] = slots[(i + n) % 3] ?? [9, 12];
      const capacity = 4 + ((i * 7 + n * 3) % 9);
      out.push({
        id: id++,
        opp: opp.id,
        start: day + a * HOUR,
        end: day + b * HOUR,
        capacity,
        filled: (i + n * 2) % (capacity + 1),
      });
    }
  });
  return out;
}

const state = {
  setupComplete: true,
  settings: {
    mode: "volunteer",
    theme: "light",
    text_size: 100,
    reduced_motion: false,
    readable_font: false,
    focus_always: false,
    tour_seen: true,
    desktop_alerts: true,
    mobile_view: false,
    language: "en",
    sync_interval_minutes: 30,
  } as Settings,
  profile: {
    id: 1,
    role: "volunteer",
    display_name: "Jamie Rivera",
    email: "jamie.rivera@example.org",
    birth_year: new Date().getFullYear() - 16,
    goal_hours: 40,
    interests: ["food", "animals", "outdoor"],
    availability: { sat: ["morning", "afternoon"], sun: ["afternoon"], wed: ["evening"] },
  } as Profile,
  shifts: buildShifts(),
  signups: [] as { id: number; shift: number; status: MySignup["status"] }[],
  hours: [] as HoursEntry[],
  goals: [] as Goal[],
  sources: [...SOURCES],
  nextId: 1000,
};

function seedMine(): void {
  const now = Date.now();
  const future = state.shifts.filter((s) => s.start > now).sort((a, b) => a.start - b.start);
  [1, 4, 7].forEach((i) => {
    const s = future[i];
    if (s) state.signups.push({ id: state.nextId++, shift: s.id, status: "planned" });
  });
  const amounts = [3, 3, 3, 3, 3, 3, 2.5, 2.5];
  amounts.forEach((h, i) => {
    const opp = OPPS[i % OPPS.length];
    state.hours.push(
      hoursRow({
        date: isoDate(now - (10 + i * 9) * DAY),
        hours: h,
        org_id: opp?.org_id ?? 1,
        method: "checkin",
        title: opp?.title ?? null,
      }),
    );
  });
  state.hours.push(
    hoursRow({
      date: isoDate(now - 20 * DAY),
      hours: 1.5,
      org_id: 3,
      method: "self",
      note: "Set up the book drive table at school",
    }),
  );
  state.goals.push({
    id: 1,
    name: "Presidential Volunteer Service Award",
    target_hours: 40,
    due_date: isoDate(now + 150 * DAY),
    earned: 0,
    percent: 0,
  });
}

function isoDate(ms: number): string {
  const d = new Date(ms);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function hoursRow(a: {
  date: string;
  hours: number;
  org_id: number;
  method: HoursEntry["verification_method"];
  title?: string | null;
  note?: string;
  corrects?: number;
}): HoursEntry {
  const id = state.nextId++;
  return {
    id,
    date: a.date,
    hours: a.hours,
    org_id: a.org_id,
    org_name: ORGS[a.org_id - 1] ?? "Organization",
    shift_id: null,
    shift_title: a.title ?? null,
    note: a.note ?? null,
    verification_method: a.method,
    verified_by: a.method === "self" ? null : `${ORGS[a.org_id - 1]} kiosk`,
    corrects_id: a.corrects ?? null,
    superseded: false,
    hash: id.toString(16).padStart(64, "0"),
  };
}

seedMine();

const opp = (id: number): MockOpp => OPPS.find((o) => o.id === id) ?? (OPPS[0] as MockOpp);
const iso = (ms: number) => new Date(ms).toISOString();
const brief = (s: MockShift): ShiftBrief => ({
  id: s.id,
  title: opp(s.opp).title,
  org_name: ORGS[opp(s.opp).org_id - 1] ?? "",
  starts_at: iso(s.start),
  ends_at: iso(s.end),
});
const BUFFER = 30 * 60_000;
const overlaps = (a: MockShift, b: MockShift) =>
  a.start < b.end + BUFFER && b.start < a.end + BUFFER;
const activeMine = () =>
  state.signups.filter((x) => x.status === "planned" || x.status === "confirmed");
const myShifts = () =>
  activeMine()
    .map((x) => state.shifts.find((s) => s.id === x.shift))
    .filter((s): s is MockShift => !!s);

function shiftView(s: MockShift): ShiftView {
  const o = opp(s.opp);
  const mine = activeMine().find((x) => x.shift === s.id);
  return {
    ...brief(s),
    opportunity_id: o.id,
    location_text: o.location_text,
    category: o.category,
    min_age: o.min_age,
    capacity: s.capacity,
    filled: s.filled,
    open_spots: Math.max(0, s.capacity - s.filled),
    source_url: null,
    source_type: SOURCES[o.source - 1]?.type ?? "rally",
    removed: false,
    also_on: o.id === 1 ? ["Community Calendar"] : [],
    my_signup_id: mine?.id ?? null,
    my_status: mine?.status ?? null,
    conflicts: mine
      ? []
      : myShifts()
          .filter((m) => m.id !== s.id && overlaps(m, s))
          .map(brief),
    eligible: !o.min_age || new Date().getFullYear() - (state.profile.birth_year ?? 0) >= o.min_age,
  };
}

function card(o: MockOpp, shifts: MockShift[]): OpportunityCard {
  const up = shifts.sort((a, b) => a.start - b.start);
  const first = up[0];
  const src = SOURCES[o.source - 1];
  return {
    id: o.id,
    title: o.title,
    description: o.description,
    org_id: o.org_id,
    org_name: ORGS[o.org_id - 1] ?? "",
    category: o.category,
    tags: o.tags,
    location_text: o.location_text,
    min_age: o.min_age,
    source_type: src?.type ?? "rally",
    source_label: src?.label ?? "Rally Together",
    next_shift: first
      ? { id: first.id, starts_at: iso(first.start), ends_at: iso(first.end) }
      : null,
    upcoming_shifts: up.length,
    open_spots_total: up.reduce((n, s) => n + Math.max(0, s.capacity - s.filled), 0),
    interest_match: o.tags.filter((t) => state.profile.interests.includes(t)),
  };
}

function totals() {
  const replaced = new Set(state.hours.map((h) => h.corrects_id).filter(Boolean));
  const live = state.hours.filter((h) => !replaced.has(h.id));
  const total = live.reduce((n, h) => n + h.hours, 0);
  const verified = live
    .filter((h) => h.verification_method !== "self")
    .reduce((n, h) => n + h.hours, 0);
  return { total, verified, self: total - verified };
}

function goals(): Goal[] {
  const earned = totals().total;
  return state.goals.map((g) => ({
    ...g,
    earned,
    percent: Math.min(100, Math.round((100 * earned) / g.target_hours)),
  }));
}

const alerts: AlertItem[] = [
  {
    id: 1,
    kind: "slot.opened",
    payload: {
      shift_id: 7,
      opportunity_id: 2,
      title: "Winter Coat & Food Drive",
      org_name: ORGS[0],
      starts_at: iso(Date.now() + 3 * DAY),
      open_spots: 2,
    },
    created_at: iso(Date.now() - HOUR),
    read: false,
  },
];

const upcoming = (o: MockOpp) => state.shifts.filter((s) => s.opp === o.id && s.start > Date.now());

let mockOffline = false;

/** Test hook: pretend the last sync couldn't reach the internet. */
export function setMockOffline(offline: boolean): void {
  mockOffline = offline;
}

/** The mock bridge itself. */
export const mockBridge: RallyBridge = {
  ping: async () => ok("pong (mock)"),
  get_app_state: async () =>
    ok<AppState>({
      version: "mock",
      has_profile: state.setupComplete,
      setup_complete: state.setupComplete,
      display_name: state.profile.display_name,
      demo: state.setupComplete,
      mode: state.settings.mode,
      offline: mockOffline,
      needs_repair: state.sources
        .filter((x) => x.status === "needs_repair")
        .map((x) => ({ id: x.id, label: x.label })),
    }),
  set_mode: async (mode) => {
    state.settings = { ...state.settings, mode };
    return ok(state.settings);
  },
  get_settings: async () => ok(state.settings),
  update_settings: async (patch) => {
    state.settings = { ...state.settings, ...patch };
    return ok(state.settings);
  },
  load_demo_data: async () => {
    state.setupComplete = true;
    return ok(true);
  },
  reset_demo_data: async () => ok(true),
  set_demo_mode: async (enabled) => {
    state.setupComplete = enabled;
    return ok(enabled);
  },
  backup_data: async (password) => {
    if (!password) return fail("REQUIRED", "Enter a password for the backup.", "password");
    if (password.length < 8)
      return fail(
        "PASSWORD_LENGTH",
        "Use at least 8 characters so the backup is hard to guess.",
        "password",
      );
    return ok({ path: "Downloads/rally-backup.rallybackup", cancelled: false });
  },
  restore_data: async (password) => {
    if (!password) return fail("REQUIRED", "Enter the backup's password.", "password");
    if (password !== "correct horse")
      return fail(
        "BACKUP_PASSWORD",
        "That password doesn't open this backup. Check it and try again.",
        "password",
      );
    return ok({ restored: true, cancelled: false });
  },
  get_diagnostics: async () =>
    ok({ text: "Rally Together diagnostics\nVersion: mock\nHours ledger: intact\nNetwork: ok" }),
  send_test_event: async () => {
    setTimeout(
      () => emit({ name: "test.ping", payload: { message: "Test notification from the mock" } }),
      50,
    );
    return ok(true);
  },
  open_external: async (url) => {
    window.open(url, "_blank", "noopener");
    return ok(true);
  },
  pick_file: async () => fail("CONFLICT", "File picking needs the desktop app."),
  get_profile: async () => ok(state.setupComplete ? state.profile : null),
  save_profile: async (data) => {
    if (!data.display_name?.trim()) return fail("REQUIRED", "Name is required.", "display_name");
    state.profile = {
      ...state.profile,
      ...data,
      email: data.email || null,
      birth_year: data.birth_year ? Number(data.birth_year) : null,
      goal_hours: data.goal_hours ? Number(data.goal_hours) : null,
    };
    return ok(state.profile);
  },
  complete_setup: async (data) => {
    const result = await mockBridge.save_profile(data);
    if (result.ok) {
      state.setupComplete = true;
      state.settings.mode = data.role;
    }
    return result;
  },
  list_connector_types: async () =>
    ok([
      { type: "csv", label: "Spreadsheet (CSV)", requires_browser: false, available: true },
      {
        type: "ical_feed",
        label: "Calendar feed (iCal)",
        requires_browser: false,
        available: true,
      },
      {
        type: "signupgenius_web",
        label: "SignUpGenius signup page",
        requires_browser: true,
        available: true,
      },
      { type: "googleforms", label: "Google Form", requires_browser: false, available: true },
      { type: "signupcom", label: "SignUp.com page", requires_browser: true, available: true },
      {
        type: "signupgenius_api",
        label: "SignUpGenius API (Premium key)",
        requires_browser: false,
        available: false,
      },
    ]),
  list_sources: async () => ok(state.sources),
  preview_csv: async () => fail("CONFLICT", "CSV import needs the desktop app."),
  add_source: async (type, config) => {
    const url = String(config.url ?? "");
    if (type !== "csv" && !url.startsWith("https://"))
      return fail("URL_FORMAT", "Enter a full web address starting with https://.", "url");
    if (type === "signupgenius_web" && !/signupgenius\.com/.test(url))
      return fail(
        "SOURCE_URL_MISMATCH",
        "This connector only accepts links from signupgenius.com.",
        "url",
      );
    if (type === "signupcom" && !/^https:\/\/(www\.)?signup\.com\//.test(url))
      return fail(
        "SOURCE_URL_MISMATCH",
        "This connector only accepts links from signup.com.",
        "url",
      );
    const src: Source = {
      id: state.nextId++,
      type,
      label: String(config.label || `${type}: ${url}`),
      config,
      status: "ok",
      fail_count: 0,
      last_error: null,
      last_sync_at: null,
      last_success_at: null,
      is_demo: false,
    };
    state.sources.push(src);
    return ok(src);
  },
  repair_source: async (id, config) => {
    const src = state.sources.find((x) => x.id === id);
    if (!src) return fail("NOT_FOUND", "That source was not found.");
    const url = String(config.url ?? "");
    if (!url.startsWith("https://"))
      return fail("URL_FORMAT", "Enter a full web address starting with https://.", "url");
    Object.assign(src, {
      config: { ...src.config, url },
      status: "ok",
      fail_count: 0,
      last_error: null,
      last_success_at: new Date().toISOString(),
    });
    return ok({
      source: { ...src, self_test: { ok: true, records: 4, message: "OK" } },
      sync: {
        source_id: id,
        changed: true,
        skipped: null,
        created: 4,
        updated: 0,
        removed: 0,
        slots_opened: 0,
      },
      fixed: true,
    });
  },
  remove_source: async (id) => {
    state.sources = state.sources.filter((s) => s.id !== id);
    return ok(true);
  },
  sync_source: async (id) =>
    ok({
      source_id: id,
      changed: false,
      skipped: "demo",
      created: 0,
      updated: 0,
      removed: 0,
      slots_opened: 0,
    }),
  sync_all: async () => ok([]),
  get_source_health: async (id) => {
    const s = state.sources.find((x) => x.id === id);
    if (!s) return fail("NOT_FOUND", "Source not found.");
    return ok({ ...s, self_test: { ok: true, records: 4, message: "OK" } });
  },
  get_dashboard: async () => {
    const mine = new Set(myShifts().map((s) => s.opp));
    const suggestions = OPPS.filter((o) => !mine.has(o.id) && upcoming(o).length)
      .map((o) => ({
        ...card(o, upcoming(o)),
        reasons: o.tags
          .filter((t) => state.profile.interests.includes(t))
          .slice(0, 2)
          .map((t) => `matches_interest:${t}`),
      }))
      .sort((a, b) => b.interest_match.length - a.interest_match.length)
      .slice(0, 3);
    return ok({
      display_name: state.profile.display_name,
      next_shifts: myShifts()
        .filter((s) => s.start > Date.now())
        .sort((a, b) => a.start - b.start)
        .map(shiftView),
      hours: totals(),
      goal_hours: state.profile.goal_hours,
      goals: goals(),
      suggestions,
      alerts,
    });
  },
  get_feed_facets: async () =>
    ok({
      organizations: ORGS.map((name, i) => ({ id: i + 1, name })),
      categories: ["Animal care", "Education", "Food security"],
      source_types: ["csv", "ical_feed", "signupgenius_web"],
    }),
  search_opportunities: async (f = {}) => {
    if (f.date_from && f.date_to && f.date_from > f.date_to)
      return fail(
        "RANGE_START_AFTER_END",
        "The start date must be before the end date.",
        "date_to",
      );
    const text = (f.text ?? "").toLowerCase();
    const cards = OPPS.filter(
      (o) =>
        (!f.categories?.length || f.categories.includes(o.category)) &&
        (!f.org_ids?.length || f.org_ids.includes(o.org_id)),
    )
      .filter(
        (o) =>
          !text ||
          `${o.title} ${o.description} ${ORGS[o.org_id - 1]} ${o.tags.join(" ")}`
            .toLowerCase()
            .includes(text),
      )
      .map((o) => {
        let shifts = upcoming(o);
        if (f.open_only) shifts = shifts.filter((s) => s.filled < s.capacity);
        if (f.date_from)
          shifts = shifts.filter((s) => s.end >= new Date(`${f.date_from}T00:00`).getTime());
        if (f.date_to)
          shifts = shifts.filter((s) => s.start <= new Date(`${f.date_to}T23:59`).getTime());
        if (f.source_types?.length)
          shifts = shifts.filter(() => f.source_types?.includes(SOURCES[o.source - 1]?.type ?? ""));
        return shifts.length ? card(o, shifts) : null;
      })
      .filter((c): c is OpportunityCard => c !== null);
    return ok(
      cards.sort((a, b) =>
        (a.next_shift?.starts_at ?? "").localeCompare(b.next_shift?.starts_at ?? ""),
      ),
    );
  },
  get_opportunity: async (id) => {
    const o = OPPS.find((x) => x.id === id);
    if (!o) return fail("NOT_FOUND", `Opportunity ${id} was not found.`);
    return ok({ ...card(o, upcoming(o)), shifts: upcoming(o).map(shiftView) });
  },
  list_my_signups: async (range = {}) => {
    const from = range.from ? new Date(range.from).getTime() : -Infinity;
    const to = range.to ? new Date(range.to).getTime() : Infinity;
    return ok(
      state.signups
        .map((x) => ({ x, s: state.shifts.find((s) => s.id === x.shift) }))
        .filter(
          (r): r is { x: (typeof state.signups)[number]; s: MockShift } =>
            !!r.s && r.s.end >= from && r.s.start <= to,
        )
        .sort((a, b) => a.s.start - b.s.start)
        .map(({ x, s }) => ({
          id: x.id,
          status: x.status,
          checked_in_at: null,
          shift: shiftView(s),
        })),
    );
  },
  record_signup: async (shiftId, confirm = false) => {
    const s = state.shifts.find((x) => x.id === shiftId);
    if (!s || s.end < Date.now())
      return fail("SHIFT_UNAVAILABLE", "This shift is no longer available.", "shift_id");
    if (activeMine().some((x) => x.shift === shiftId))
      return fail("ALREADY_SIGNED_UP", "You're already signed up for this shift.", "shift_id");
    const view = shiftView(s);
    if (!view.eligible)
      return fail(
        "UNDER_MIN_AGE",
        `This shift is for volunteers ${view.min_age} and older.`,
        "shift_id",
      );
    if (view.conflicts.length && !confirm)
      return fail(
        "SHIFT_CONFLICT",
        "This shift overlaps another shift you signed up for (including 30 minutes of travel time).",
        "shift_id",
        { conflicts: view.conflicts },
      );
    const signup = { id: state.nextId++, shift: shiftId, status: "planned" as const };
    state.signups.push(signup);
    return ok({ id: signup.id, status: signup.status, shift: shiftView(s) });
  },
  cancel_signup: async (id) => {
    const x = state.signups.find((s) => s.id === id);
    if (!x) return fail("NOT_FOUND", "That signup was not found.");
    x.status = "cancelled";
    return ok({ id, status: x.status });
  },
  check_conflicts: async (shiftId) => {
    const s = state.shifts.find((x) => x.id === shiftId);
    return ok(
      s
        ? myShifts()
            .filter((m) => m.id !== s.id && overlaps(m, s))
            .map(brief)
        : [],
    );
  },
  export_calendar: async () => {
    const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Rally Together//Mock//EN"];
    const stamp = (ms: number) =>
      new Date(ms).toISOString().replace(/[-:]/g, "").replace(/\.\d+/, "");
    myShifts().forEach((s) =>
      lines.push(
        "BEGIN:VEVENT",
        `UID:rally-shift-${s.id}@rally.local`,
        `DTSTAMP:${stamp(Date.now())}`,
        `DTSTART:${stamp(s.start)}`,
        `DTEND:${stamp(s.end)}`,
        `SUMMARY:${opp(s.opp).title}`,
        "END:VEVENT",
      ),
    );
    lines.push("END:VCALENDAR");
    return ok({ path: null, cancelled: false, content: lines.join("\r\n") });
  },
  list_hours: async () => {
    const replaced = new Set(state.hours.map((h) => h.corrects_id).filter(Boolean));
    return ok({
      entries: [...state.hours]
        .sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id)
        .map((h) => ({ ...h, superseded: replaced.has(h.id) })),
      totals: totals(),
      goal_hours: state.profile.goal_hours,
      ledger: { ok: true, checked: state.hours.length, broken_at_id: null },
    });
  },
  add_manual_hours: async (e) => {
    const hours = Number(e.hours);
    if (!e.date) return fail("DATE_FORMAT", "Date must be a valid date.", "date");
    if (Number.isNaN(hours)) return fail("NUMBER_FORMAT", "Hours must be a number.", "hours");
    if (hours < 0.25 || hours > 24)
      return fail("HOURS_RANGE", "Hours must be between 0.25 and 24.", "hours");
    if (e.date > isoDate(Date.now()))
      return fail("HOURS_IN_FUTURE", "You can't log hours for a future date.", "date");
    if (!e.org_id && !e.org_name?.trim())
      return fail("REQUIRED", "Organization is required.", "org_name");
    const row = hoursRow({
      date: e.date,
      hours,
      org_id: e.org_id ?? 1,
      method: "self",
      note: e.note,
    });
    if (!e.org_id && e.org_name) row.org_name = e.org_name;
    state.hours.push(row);
    return ok(row);
  },
  correct_hours: async (id, data) => {
    const old = state.hours.find((h) => h.id === id);
    if (!old) return fail("NOT_FOUND", "That entry was not found.");
    if (!data.note.trim())
      return fail("REQUIRED", "Reason for the correction is required.", "note");
    const row = hoursRow({
      date: old.date,
      hours: Number(data.hours),
      org_id: old.org_id ?? 1,
      method: "self",
      note: data.note,
      corrects: id,
    });
    state.hours.push(row);
    return ok(row);
  },
  verify_ledger: async () => ok({ ok: true, checked: state.hours.length, broken_at_id: null }),
  get_goals: async () => ok(goals()),
  save_goal: async (g) => {
    const target = Number(g.target_hours);
    if (!g.name.trim()) return fail("REQUIRED", "Goal name is required.", "name");
    if (Number.isNaN(target) || target < 1 || target > 2000)
      return fail("GOAL_RANGE", "Goal must be between 1 and 2000 hours.", "target_hours");
    if (g.due_date && g.due_date <= isoDate(Date.now()))
      return fail("GOAL_DATE_PAST", "Pick a goal date in the future.", "due_date");
    if (target <= totals().total)
      return fail(
        "GOAL_BELOW_EARNED",
        `You already have ${totals().total} hours. Set a goal above that.`,
        "target_hours",
      );
    const goal: Goal = {
      id: g.id ?? state.nextId++,
      name: g.name,
      target_hours: target,
      due_date: g.due_date || null,
      earned: 0,
      percent: 0,
    };
    state.goals = [...state.goals.filter((x) => x.id !== goal.id), goal];
    return ok(goals().find((x) => x.id === goal.id) ?? goal);
  },
  delete_goal: async (id) => {
    state.goals = state.goals.filter((g) => g.id !== id);
    return ok(true);
  },
  list_events: async () => ok(mockEvents()),
  list_roster: async (f = {}) => ok(mockRoster(f.text ?? "")),
  get_org_dashboard: async () =>
    ok({
      upcoming_shifts: 30,
      fill_rate: 0.62,
      open_spots: 74,
      at_risk_count: mockAtRisk().length,
      no_show_rate: 0.11,
      at_risk: mockAtRisk(),
    }),
  ...organizerMock,
  ...reportsMock,
  ...helpMock,
};

/** Test hook: add a source whose page layout changed, so the repair banner shows. */
export function addMockBrokenSource(): number {
  const id = state.nextId++;
  state.sources.push({
    id,
    type: "signupgenius_web",
    label: "Hillside Pantry sheet",
    config: { url: "https://www.signupgenius.com/go/old-link", self_test_ok: true },
    status: "needs_repair",
    fail_count: 2,
    last_error: "The signup table was not found; the page layout may have changed.",
    last_sync_at: new Date().toISOString(),
    last_success_at: null,
    is_demo: false,
  });
  return id;
}

/** Test hook: pretend this is a fresh install (setup not finished). */
export function setMockFreshInstall(fresh: boolean): void {
  state.setupComplete = !fresh;
}
