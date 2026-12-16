import { MOCK_QR } from "./mockQrData";
/**
 * Browser mock for the organizer methods (events, shifts, roster people, kiosk).
 * Same rules as the Python services, in miniature, so the UI can be built and tested
 * without Python. All names are fictional.
 */
import type {
  CheckinInfo,
  EventQr,
  Envelope,
  EventDetail,
  EventShift,
  ForecastRow,
  HoursEntry,
  KioskRow,
  MatchResult,
  MatchRow,
  PersonDetail,
  RallyBridge,
  SignupStatus,
} from "./types";

const HOUR = 3_600_000;
const DAY = 24 * HOUR;

const ok = <T>(data: T): Envelope<T> => ({ ok: true, data });
const fail = <T>(code: string, message: string, field: string | null = null): Envelope<T> => ({
  ok: false,
  error: { code, message, field },
});

const PEOPLE = [
  "Jamie Rivera",
  "Avery Ashford",
  "Blake Dunmore",
  "Cameron Hollis",
  "Dakota Juniper",
  "Elliot Marlowe",
  "Finley Ostrander",
  "Harper Quill",
];
const ORGS = ["Maple Street Food Bank", "Riverbend Animal Rescue", "Lakeside Literacy Project"];

interface MShift {
  id: number;
  event: number;
  role: string;
  min_age: number | null;
  start: number;
  end: number;
  capacity: number;
}
interface MSignup {
  id: number;
  shift: number;
  person: number;
  status: SignupStatus;
}
interface MEvent {
  id: number;
  title: string;
  org: string;
  location: string;
  starts_on: string;
  ends_on: string;
  description: string;
}

const iso = (ms: number) => new Date(ms).toISOString();
const isoDate = (ms: number) => iso(ms).slice(0, 10);
const startOfHour = (ms: number) => ms - (ms % HOUR);

const now0 = startOfHour(Date.now());
const s: {
  events: MEvent[];
  shifts: MShift[];
  signups: MSignup[];
  hours: (HoursEntry & { person: number })[];
  nextId: number;
} = {
  events: [
    {
      id: 1,
      title: "Weekday Pantry Shift",
      org: ORGS[0] ?? "",
      location: "412 Maple Street Warehouse",
      starts_on: isoDate(now0),
      ends_on: isoDate(now0),
      description: "Restock shelves and hand out groceries to neighbors.",
    },
    {
      id: 2,
      title: "Winter Coat & Food Drive",
      org: ORGS[0] ?? "",
      location: "412 Maple Street Warehouse",
      starts_on: isoDate(now0 + 3 * DAY),
      ends_on: isoDate(now0 + 5 * DAY),
      description: "Sort donated coats and pack food boxes.",
    },
    {
      id: 3,
      title: "Adoption Fair",
      org: ORGS[1] ?? "",
      location: "88 Riverbend Road Shelter",
      starts_on: isoDate(now0 - 9 * DAY),
      ends_on: isoDate(now0 - 8 * DAY),
      description: "Greet visitors and walk dogs for meet-and-greets.",
    },
  ],
  shifts: [
    {
      id: 1,
      event: 1,
      role: "Weekday Pantry Shift",
      min_age: null,
      start: now0 - HOUR,
      end: now0 + 2 * HOUR,
      capacity: 8,
    },
    {
      id: 2,
      event: 2,
      role: "Coat sorting",
      min_age: 14,
      start: now0 + 3 * DAY,
      end: now0 + 3 * DAY + 3 * HOUR,
      capacity: 6,
    },
    {
      id: 3,
      event: 2,
      role: "Food box packing",
      min_age: null,
      start: now0 + 4 * DAY,
      end: now0 + 4 * DAY + 3 * HOUR,
      capacity: 10,
    },
    {
      id: 4,
      event: 3,
      role: "Adoption Fair",
      min_age: 16,
      start: now0 - 9 * DAY,
      end: now0 - 9 * DAY + 3 * HOUR,
      capacity: 6,
    },
  ],
  signups: [],
  hours: [],
  nextId: 5000,
};
// Today's shift: six people including the demo volunteer. Future: a few. Past: history.
[0, 1, 2, 3, 4, 5].forEach((p) =>
  s.signups.push({ id: s.nextId++, shift: 1, person: p, status: "planned" }),
);
[1, 3].forEach((p) => s.signups.push({ id: s.nextId++, shift: 2, person: p, status: "planned" }));
[2, 4, 6].forEach((p) =>
  s.signups.push({ id: s.nextId++, shift: 3, person: p, status: "planned" }),
);
(
  [
    [1, "attended"],
    [2, "attended"],
    [5, "no_show"],
    [7, "attended"],
  ] as const
).forEach(([p, status]) => s.signups.push({ id: s.nextId++, shift: 4, person: p, status }));
s.signups
  .filter((x) => x.shift === 4 && x.status === "attended")
  .forEach((x) => s.hours.push(entry(x.person, 4, 3, "checkin", `${ORGS[1]} kiosk`)));
s.hours.push({
  ...entry(3, null, 2, "self", null),
  note: "Helped set up the book drive table",
});

function entry(
  person: number,
  shift: number | null,
  hours: number,
  method: HoursEntry["verification_method"],
  verifiedBy: string | null,
  corrects: number | null = null,
): HoursEntry & { person: number } {
  const sh = s.shifts.find((x) => x.id === shift);
  const ev = s.events.find((e) => e.id === sh?.event);
  return {
    id: s.nextId++,
    person,
    date: isoDate(sh?.start ?? Date.now() - 12 * DAY),
    hours,
    org_id: null,
    org_name: ev?.org ?? ORGS[2] ?? null,
    shift_id: shift,
    shift_title: sh?.role ?? null,
    note: null,
    verification_method: method,
    verified_by: verifiedBy,
    corrects_id: corrects,
    superseded: false,
    hash: Math.random().toString(16).slice(2).padEnd(64, "0"),
  };
}

const active = (shift: number) =>
  s.signups.filter(
    (x) =>
      x.shift === shift &&
      (x.status === "planned" || x.status === "confirmed" || x.status === "attended"),
  );

/** Fill-curve stand-in: half of the final signups are usually in 72 hours ahead. */
const MOCK_SHARE = 0.7;

function forecastRow(sh: MShift): ForecastRow | null {
  if (sh.start <= Date.now()) return null;
  const filled = active(sh.id).length;
  const hoursBefore = (sh.start - Date.now()) / HOUR;
  const projected = Math.min(1, filled / MOCK_SHARE / sh.capacity);
  return {
    shift_id: sh.id,
    event_id: sh.event,
    title: sh.role,
    org_name: s.events.find((e) => e.id === sh.event)?.org ?? "",
    starts_at: iso(sh.start),
    capacity: sh.capacity,
    filled,
    open_spots: Math.max(0, sh.capacity - filled),
    hours_before: Math.round(hoursBefore * 10) / 10,
    projected_fill: Math.round(projected * 100) / 100,
    at_risk: hoursBefore <= 72 && projected < 0.8,
    basis: "history",
    history: 6,
  };
}

/**
 * A real, scannable QR code for an event's check-in link, drawn from the grids that
 * scripts/gen_mock_qr.py made with the same library the desktop app uses. Events with no
 * stored grid fall back to an empty white square rather than a fake pattern.
 */
function mockQr(eventId: number): string {
  const rows = (MOCK_QR[eventId] ?? "").split(" ").filter(Boolean);
  const size = rows.length;
  const pad = 2;
  const cells: string[] = [];
  rows.forEach((hex, y) => {
    const bits = BigInt(`0x${hex}`)
      .toString(2)
      .padStart(hex.length * 4, "0");
    const offset = bits.length - size;
    for (let x = 0; x < size; x++) {
      if (bits[offset + x] === "1") cells.push(`M${x + pad} ${y + pad}h1v1h-1z`);
    }
  });
  const box = size + pad * 2;
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${box} ${box}" shape-rendering="crispEdges">` +
    `<rect width="${box}" height="${box}" fill="#fff"/><path d="${cells.join("")}" fill="#000"/></svg>`;
  return `data:image/svg+xml;base64,${btoa(svg)}`;
}

/** In the preview, Jamie (person 0) is on today's shift 1 at event 1. */
const ME = 0;

const REASONS: MatchRow["reasons"][] = [
  [{ code: "available" }, { code: "interest", tags: ["food", "sorting"] }],
  [
    { code: "history", attended: 4 },
    { code: "nearby", km: 2.3 },
  ],
  [
    { code: "interest", tags: ["food"] },
    { code: "nearby", km: 6.1 },
  ],
  [{ code: "available" }],
];

function eventShift(sh: MShift): EventShift {
  const filled = active(sh.id).length;
  return {
    id: sh.id,
    role: sh.role,
    category: null,
    min_age: sh.min_age,
    starts_at: iso(sh.start),
    ends_at: iso(sh.end),
    capacity: sh.capacity,
    filled,
    open_spots: Math.max(0, sh.capacity - filled),
    editable: true,
    source_label: null,
    forecast: forecastRow(sh),
    signups: s.signups
      .filter((x) => x.shift === sh.id)
      .map((x) => ({
        id: x.id,
        user_id: x.person + 1,
        display_name: PEOPLE[x.person] ?? "",
        status: x.status,
      })),
  };
}

function eventDetail(id: number): EventDetail | null {
  const e = s.events.find((x) => x.id === id);
  if (!e) return null;
  return {
    id: e.id,
    title: e.title,
    description: e.description,
    location_text: e.location,
    org_id: ORGS.indexOf(e.org) + 1,
    org_name: e.org,
    starts_on: e.starts_on,
    ends_on: e.ends_on,
    shifts: s.shifts
      .filter((x) => x.event === id)
      .sort((a, b) => a.start - b.start)
      .map(eventShift),
  };
}

/** Live (not replaced) hours entries. */
function live(): (HoursEntry & { person: number })[] {
  const replaced = new Set(s.hours.map((h) => h.corrects_id).filter(Boolean));
  return s.hours.filter((h) => !replaced.has(h.id));
}

function person(userId: number): PersonDetail | null {
  const p = userId - 1;
  if (!PEOPLE[p]) return null;
  const mine = s.signups.filter((x) => x.person === p);
  const past = mine.filter(
    (x) => (s.shifts.find((sh) => sh.id === x.shift)?.end ?? 0) < Date.now(),
  );
  const attended = past.filter((x) => x.status === "attended").length;
  const counted = past.filter((x) => x.status !== "cancelled").length;
  const hours = live().filter((h) => h.person === p);
  return {
    id: userId,
    display_name: PEOPLE[p] ?? "",
    email: `${(PEOPLE[p] ?? "").split(" ")[0]?.toLowerCase()}@example.org`,
    interests: ["food"],
    reliability: {
      score: counted ? Math.round((attended / counted) * 100) / 100 : null,
      attended,
      counted,
    },
    signups: mine.map((x) => {
      const sh = s.shifts.find((y) => y.id === x.shift);
      const ev = s.events.find((e) => e.id === sh?.event);
      return {
        id: x.id,
        shift_id: x.shift,
        title: sh?.role ?? "",
        org_name: ev?.org ?? "",
        starts_at: iso(sh?.start ?? 0),
        ends_at: iso(sh?.end ?? 0),
        status: x.status,
        past: (sh?.end ?? 0) < Date.now(),
      };
    }),
    hours,
    total_hours: hours.reduce((a, h) => a + h.hours, 0),
  };
}

function kioskRow(x: MSignup): KioskRow {
  const sh = s.shifts.find((y) => y.id === x.shift);
  const ev = s.events.find((e) => e.id === sh?.event);
  return {
    signup_id: x.id,
    display_name: PEOPLE[x.person] ?? "",
    shift_title: sh?.role ?? "",
    org_name: ev?.org ?? "",
    starts_at: iso(sh?.start ?? 0),
    ends_at: iso(sh?.end ?? 0),
    status: x.status,
    checked_in_at: x.status === "attended" ? iso(Date.now()) : null,
  };
}

function voidHours(p: number, shift: number, note: string) {
  live()
    .filter((h) => h.person === p && h.shift_id === shift && h.hours > 0)
    .forEach((h) =>
      s.hours.push({ ...entry(p, shift, 0, h.verification_method, h.verified_by, h.id), note }),
    );
}

function credit(p: number, shift: number, method: HoursEntry["verification_method"], by: string) {
  if (live().some((h) => h.person === p && h.shift_id === shift && h.hours > 0)) return;
  const sh = s.shifts.find((y) => y.id === shift);
  if (!sh) return;
  s.hours.push(entry(p, shift, (sh.end - sh.start) / HOUR, method, by));
}

const ORGANIZER = "Jamie Rivera";

/** Organizer half of the mock bridge. */
export const organizerMock: Pick<
  RallyBridge,
  | "list_orgs"
  | "get_event"
  | "save_event"
  | "duplicate_event"
  | "save_shift"
  | "import_sheet"
  | "get_person"
  | "mark_attendance"
  | "verify_hours"
  | "kiosk_search"
  | "kiosk_check_in"
  | "kiosk_undo"
  | "get_forecast"
  | "suggest_volunteers"
  | "assign_volunteer"
  | "kiosk_qr_codes"
  | "get_checkin"
  | "self_check_in"
  | "take_launch_route"
> = {
  get_forecast: async (eventId) =>
    ok(
      s.shifts
        .filter((x) => x.event === eventId)
        .map(forecastRow)
        .filter((r): r is ForecastRow => !!r),
    ),
  suggest_volunteers: async (shiftId) => {
    const sh = s.shifts.find((x) => x.id === shiftId);
    if (!sh) return fail("NOT_FOUND", "That shift was not found.");
    const on = new Set(active(shiftId).map((x) => x.person));
    const matches: MatchRow[] = PEOPLE.map((name, p) => ({ name, p }))
      .filter(({ p }) => p > 0 && !on.has(p))
      .map(({ name, p }, i) => ({
        user_id: p + 1,
        display_name: name,
        email: `${name.split(" ")[0]?.toLowerCase()}@example.org`,
        score: 88 - i * 7,
        reliability: { score: 0.9 - i * 0.1, attended: 9 - i, counted: 10 },
        reasons: REASONS[i % REASONS.length] ?? [],
      }));
    const result: MatchResult = {
      shift_id: shiftId,
      can_assign: true,
      open_spots: Math.max(0, sh.capacity - active(shiftId).length),
      matches,
      excluded: { signed_up: on.size, conflict: 1, age: 0 },
    };
    return ok(result);
  },
  assign_volunteer: async (shiftId, userId) => {
    const sh = s.shifts.find((x) => x.id === shiftId);
    if (!sh) return fail("NOT_FOUND", "That shift was not found.");
    if (active(shiftId).length >= sh.capacity)
      return fail("CONFLICT", "This shift is already full.");
    const su = { id: s.nextId++, shift: shiftId, person: userId - 1, status: "planned" as const };
    s.signups.push(su);
    return ok({ signup_id: su.id, filled: active(shiftId).length });
  },
  kiosk_qr_codes: async () => {
    const now = Date.now();
    const row = (e: (typeof s.events)[number], opensAt: number | null): EventQr => {
      const link = `rallytogether://checkin?event=${e.id}`;
      const opens_at = opensAt === null ? null : new Date(opensAt).toISOString();
      return { event_id: e.id, title: e.title, org_name: e.org, link, qr: mockQr(e.id), opens_at };
    };
    const ids = new Set(
      s.shifts
        .filter((x) => x.start <= now + 12 * HOUR && x.end >= now - 12 * HOUR)
        .map((x) => x.event),
    );
    if (ids.size > 0) return ok(s.events.filter((e) => ids.has(e.id)).map((e) => row(e, null)));
    // Nothing on today: show the next event's code, which never changes, so it can be printed.
    const next = s.shifts.filter((x) => x.start > now).sort((a, b) => a.start - b.start)[0];
    const event = next && s.events.find((e) => e.id === next.event);
    return ok(next && event ? [row(event, next.start)] : []);
  },
  get_checkin: async (eventId) => {
    const e = s.events.find((x) => x.id === eventId);
    if (!e) return fail("NOT_FOUND", "That event was not found.");
    const mine = myEventSignup(eventId);
    const info: CheckinInfo = {
      event_id: e.id,
      title: e.title,
      org_name: e.org,
      location_text: e.location,
      shift: mine ? kioskRow(mine) : null,
    };
    return ok(info);
  },
  self_check_in: async (eventId) => {
    const e = s.events.find((x) => x.id === eventId);
    if (!e) return fail("NOT_FOUND", "That event was not found.");
    const mine = myEventSignup(eventId);
    if (!mine) return fail("CONFLICT", `You aren't signed up for a shift at ${e.title} today.`);
    if (mine.status === "attended") return fail("CONFLICT", "You're already checked in.");
    mine.status = "attended";
    credit(ME, mine.shift, "checkin", `${e.org} kiosk`);
    return ok(kioskRow(mine));
  },
  take_launch_route: async () => ok(null),

  list_orgs: async () => ok(ORGS.map((name, i) => ({ id: i + 1, name }))),
  get_event: async (id) => {
    const d = eventDetail(id);
    return d ? ok(d) : fail("NOT_FOUND", "That event was not found.");
  },
  save_event: async (data) => {
    if (!data.title?.trim()) return fail("REQUIRED", "Event name is required.", "title");
    if (!data.org_name?.trim()) return fail("REQUIRED", "Organization is required.", "org_name");
    if (!data.starts_on) return fail("DATE_FORMAT", "Enter a start date.", "starts_on");
    if (!data.ends_on) return fail("DATE_FORMAT", "Enter an end date.", "ends_on");
    if (data.starts_on > data.ends_on)
      return fail(
        "RANGE_START_AFTER_END",
        "The start date must be before the end date.",
        "ends_on",
      );
    const fields = {
      title: data.title,
      org: data.org_name,
      location: data.location_text ?? "",
      starts_on: data.starts_on,
      ends_on: data.ends_on,
      description: data.description ?? "",
    };
    let id = data.id;
    const existing = s.events.find((e) => e.id === id);
    if (existing) Object.assign(existing, fields);
    else {
      id = s.nextId++;
      s.events.push({ id, ...fields });
    }
    return ok(eventDetail(id ?? 0) as EventDetail);
  },
  duplicate_event: async (id, days = 7) => {
    const e = s.events.find((x) => x.id === id);
    if (!e) return fail("NOT_FOUND", "That event was not found.");
    const nid = s.nextId++;
    const shift = (d: string) => isoDate(new Date(d).getTime() + days * DAY);
    s.events.push({
      ...e,
      id: nid,
      title: `${e.title} (copy)`,
      starts_on: shift(e.starts_on),
      ends_on: shift(e.ends_on),
    });
    s.shifts
      .filter((x) => x.event === id)
      .forEach((x) =>
        s.shifts.push({
          ...x,
          id: s.nextId++,
          event: nid,
          start: x.start + days * DAY,
          end: x.end + days * DAY,
        }),
      );
    return ok(eventDetail(nid) as EventDetail);
  },
  save_shift: async (data) => {
    if (!data.role?.trim()) return fail("REQUIRED", "Role is required.", "role");
    const start = new Date(data.starts_at).getTime();
    const end = new Date(data.ends_at).getTime();
    if (Number.isNaN(start)) return fail("DATE_FORMAT", "Enter a start time.", "starts_at");
    if (Number.isNaN(end)) return fail("DATE_FORMAT", "Enter an end time.", "ends_at");
    if (end <= start)
      return fail("SHIFT_END_BEFORE_START", "The shift must end after it starts.", "ends_at");
    if (end - start > DAY)
      return fail("SHIFT_TOO_LONG", "A shift can't be longer than 24 hours.", "ends_at");
    const capacity = Number(data.capacity);
    if (!Number.isInteger(capacity) || capacity < 1 || capacity > 500)
      return fail("CAPACITY_RANGE", "Capacity must be a whole number from 1 to 500.", "capacity");
    const minAge = data.min_age === "" || data.min_age == null ? null : Number(data.min_age);
    const existing = s.shifts.find((x) => x.id === data.id);
    if (existing) {
      const taken = s.signups.filter(
        (x) => x.shift === existing.id && (x.status === "planned" || x.status === "confirmed"),
      ).length;
      if (capacity < taken)
        return fail(
          "CAPACITY_BELOW_SIGNUPS",
          `${taken} people are already signed up, so capacity can't be lower than ${taken}.`,
          "capacity",
        );
      Object.assign(existing, { role: data.role, start, end, capacity, min_age: minAge });
      return ok(eventDetail(existing.event) as EventDetail);
    }
    const event = data.event_id ?? 0;
    if (!s.events.some((e) => e.id === event))
      return fail("NOT_FOUND", "That event was not found.");
    s.shifts.push({
      id: s.nextId++,
      event,
      role: data.role,
      min_age: minAge,
      start,
      end,
      capacity,
    });
    return ok(eventDetail(event) as EventDetail);
  },
  import_sheet: async (type, config) => {
    if (!String(config.event_title ?? "").trim())
      return fail("REQUIRED", "Name the event this sheet is for.", "event_title");
    const id = s.nextId++;
    const title = String(config.event_title);
    s.events.push({
      id,
      title,
      org: String(config.org_name || ORGS[0]),
      location: "",
      starts_on: isoDate(Date.now() + 10 * DAY),
      ends_on: isoDate(Date.now() + 11 * DAY),
      description: "",
    });
    [0, 1].forEach((n) =>
      s.shifts.push({
        id: s.nextId++,
        event: id,
        role: "Volunteer",
        min_age: null,
        start: now0 + (10 + n) * DAY,
        end: now0 + (10 + n) * DAY + 3 * HOUR,
        capacity: 6,
      }),
    );
    return ok({
      source: {
        id: s.nextId++,
        type,
        label: String(config.label || title),
        status: "ok",
        last_sync_at: iso(Date.now()),
        last_error: null,
        is_demo: false,
        config: {},
        fail_count: 0,
        last_success_at: iso(Date.now()),
      },
      sync: {
        source_id: 0,
        changed: true,
        skipped: null,
        created: 2,
        updated: 0,
        removed: 0,
        slots_opened: 0,
      },
    });
  },
  get_person: async (id) => {
    const p = person(id);
    return p ? ok(p) : fail("NOT_FOUND", "That person was not found.");
  },
  mark_attendance: async (signupId, status) => {
    const su = s.signups.find((x) => x.id === signupId);
    if (!su) return fail("NOT_FOUND", "That signup was not found.");
    const sh = s.shifts.find((x) => x.id === su.shift);
    if (!sh || sh.start > Date.now())
      return fail("CONFLICT", "Attendance can be recorded once the shift has started.");
    su.status = status;
    if (status === "attended") credit(su.person, su.shift, "organizer", ORGANIZER);
    else voidHours(su.person, su.shift, `Marked no-show by ${ORGANIZER}`);
    return ok(person(su.person + 1) as PersonDetail);
  },
  verify_hours: async (entryId) => {
    const old = live().find((h) => h.id === entryId);
    if (!old) return fail("CONFLICT", "That entry was already replaced by a correction.");
    if (old.verification_method !== "self")
      return fail("CONFLICT", "Those hours are already verified.");
    s.hours.push({
      ...entry(old.person, old.shift_id, old.hours, "organizer", ORGANIZER, old.id),
      note: old.note,
    });
    return ok(person(old.person + 1) as PersonDetail);
  },
  kiosk_search: async (text = "") => {
    const needle = text.trim().toLowerCase();
    const near = (sh?: MShift) =>
      !!sh && sh.start <= Date.now() + 12 * HOUR && sh.end >= Date.now() - 12 * HOUR;
    return ok(
      s.signups
        .filter((x) => ["planned", "confirmed", "attended"].includes(x.status))
        .filter((x) => near(s.shifts.find((sh) => sh.id === x.shift)))
        .filter((x) => (PEOPLE[x.person] ?? "").toLowerCase().includes(needle))
        .sort((a, b) => (PEOPLE[a.person] ?? "").localeCompare(PEOPLE[b.person] ?? ""))
        .map(kioskRow),
    );
  },
  kiosk_check_in: async (signupId) => {
    const su = s.signups.find((x) => x.id === signupId);
    if (!su) return fail("NOT_FOUND", "That signup was not found.");
    if (su.status === "attended")
      return fail("CONFLICT", `${PEOPLE[su.person]} is already checked in.`);
    su.status = "attended";
    const sh = s.shifts.find((x) => x.id === su.shift);
    const ev = s.events.find((e) => e.id === sh?.event);
    credit(su.person, su.shift, "checkin", `${ev?.org ?? ""} kiosk`);
    return ok(kioskRow(su));
  },
  kiosk_undo: async (signupId) => {
    const su = s.signups.find((x) => x.id === signupId);
    if (!su || su.status !== "attended") return fail("CONFLICT", "That person is not checked in.");
    su.status = "confirmed";
    voidHours(su.person, su.shift, "Check-in undone at the kiosk");
    return ok(kioskRow(su));
  },
};

function myEventSignup(eventId: number) {
  const now = Date.now();
  return s.signups.find((su) => {
    const sh = s.shifts.find((x) => x.id === su.shift);
    return (
      su.person === ME &&
      sh?.event === eventId &&
      sh.start <= now + 12 * HOUR &&
      sh.end >= now - 12 * HOUR &&
      su.status !== "cancelled"
    );
  });
}

/** At-risk shifts for the mock dashboard. */
export function mockAtRisk(): ForecastRow[] {
  return s.shifts
    .map(forecastRow)
    .filter((r): r is ForecastRow => !!r && r.at_risk)
    .sort((a, b) => a.starts_at.localeCompare(b.starts_at));
}

/** Events for the mock events list (organizer-side store). */
export function mockEvents() {
  return s.events.map((e) => {
    const shifts = s.shifts.filter((x) => x.event === e.id);
    return {
      id: e.id,
      title: e.title,
      org_name: e.org,
      location_text: e.location,
      starts_on: e.starts_on,
      ends_on: e.ends_on,
      shift_count: shifts.length,
      capacity: shifts.reduce((a, x) => a + x.capacity, 0),
      filled: shifts.reduce((a, x) => a + active(x.id).length, 0),
    };
  });
}

/** Roster rows for the mock roster list. */
export function mockRoster(text = "") {
  return PEOPLE.map((name, i) => ({ name, i }))
    .filter(({ name }) => name.toLowerCase().includes(text.toLowerCase()))
    .map(({ i }) => {
      const p = person(i + 1) as PersonDetail;
      return {
        id: p.id,
        display_name: p.display_name,
        email: p.email,
        interests: p.interests,
        hours: p.total_hours,
        signups: p.signups.length,
        reliability: p.reliability,
      };
    });
}
