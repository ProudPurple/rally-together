/**
 * TypeScript mirror of the Python `Api` contract in backend/api.py.
 * Change this file together with backend/api.py and mock.ts.
 */

/** Error body returned by every failed bridge call. */
export interface ApiErrorBody {
  /** A general code (NOT_FOUND, CONFLICT, INTERNAL...) or a validation rule code. */
  code: string;
  message: string;
  field: string | null;
  details?: { conflicts?: ShiftBrief[] } & Record<string, unknown>;
}

/** The envelope every bridge method returns. */
export type Envelope<T> = { ok: true; data: T } | { ok: false; error: ApiErrorBody };

export type Mode = "volunteer" | "organizer";
export type Theme = "light" | "dark" | "contrast";
export type SignupStatus = "planned" | "confirmed" | "attended" | "no_show" | "cancelled";
export type VerificationMethod = "checkin" | "organizer" | "self";
export type Weekday = "mon" | "tue" | "wed" | "thu" | "fri" | "sat" | "sun";
export type DayPart = "morning" | "afternoon" | "evening";

/** Startup info for the shell. */
export interface AppState {
  version: string;
  has_profile: boolean;
  setup_complete: boolean;
  display_name: string | null;
  demo: boolean;
  mode: Mode;
  /** The last sync couldn't reach the internet; everything else still works. */
  offline: boolean;
  /** Sources that can't be read anymore; the shell shows a repair banner for them. */
  needs_repair: { id: number; label: string }[];
}

/** Display and sync settings. */
export interface Settings {
  mode: Mode;
  theme: Theme;
  text_size: number;
  reduced_motion: boolean;
  /** Plainer font with wider letter and word spacing. */
  readable_font: boolean;
  /** Show the focus ring even after mouse clicks. */
  focus_always: boolean;
  tour_seen: boolean;
  /** System notifications for slot alerts (volunteers) and at-risk shifts (organizers). */
  desktop_alerts: boolean;
  /** Phone-size layout with a bottom tab bar (the desktop window resizes to match). */
  mobile_view: boolean;
  language: "en" | "es";
  sync_interval_minutes: number;
}

/** The local volunteer profile. */
export interface Profile {
  id: number;
  role: Mode;
  display_name: string;
  email: string | null;
  birth_year: number | null;
  goal_hours: number | null;
  interests: string[];
  availability: Partial<Record<Weekday, DayPart[]>>;
}

/** What the setup wizard sends. */
export interface SetupData {
  role: Mode;
  display_name: string;
  email?: string;
  birth_year?: number | string | null;
  goal_hours?: number | string | null;
  interests: string[];
  availability: Partial<Record<Weekday, DayPart[]>>;
}

/** A connector the Add Source dialog offers. */
export interface ConnectorType {
  type: string;
  label: string;
  requires_browser: boolean;
  available: boolean;
}

export type SourceStatus = "ok" | "failing" | "needs_repair";

/** A connected source with health. */
export interface Source {
  id: number;
  type: string;
  label: string;
  config: Record<string, unknown>;
  status: SourceStatus;
  fail_count: number;
  last_error: string | null;
  last_sync_at: string | null;
  last_success_at: string | null;
  is_demo: boolean;
}

/** Source plus its fixture self-test. */
export interface SourceHealth extends Source {
  self_test: { ok: boolean; records: number; message: string };
}

/** CSV column-mapping preview. */
export interface CsvPreview {
  headers: string[];
  rows: Record<string, string>[];
  suggested: Record<string, string>;
}

/** Summary of one sync run. */
export interface SyncResult {
  source_id: number;
  changed: boolean;
  skipped: string | null;
  created: number;
  updated: number;
  removed: number;
  /** New shifts recognized as copies of a shift from another source. */
  merged?: number;
  error?: string | null;
  slots_opened: number;
}

/** Minimal shift info for conflicts and alerts. */
export interface ShiftBrief {
  id: number;
  title: string;
  org_name: string;
  starts_at: string;
  ends_at: string;
}

/** Full shift row. */
export interface ShiftView extends ShiftBrief {
  opportunity_id: number;
  location_text: string | null;
  category: string | null;
  min_age: number | null;
  capacity: number | null;
  filled: number | null;
  open_spots: number | null;
  source_url: string | null;
  source_type: string;
  removed: boolean;
  /** Other sites listing the same shift (merged duplicates). */
  also_on: string[];
  my_signup_id: number | null;
  my_status: SignupStatus | null;
  conflicts: ShiftBrief[];
  eligible: boolean;
}

/** Discover feed card. */
export interface OpportunityCard {
  id: number;
  title: string;
  description: string | null;
  org_id: number;
  org_name: string;
  category: string | null;
  tags: string[];
  location_text: string | null;
  min_age: number | null;
  source_type: string;
  source_label: string;
  next_shift: { id: number; starts_at: string; ends_at: string } | null;
  upcoming_shifts: number;
  open_spots_total: number | null;
  interest_match: string[];
  /** Only on dashboard suggestions: reason keys like "matches_interest:food". */
  reasons?: string[];
}

/** Opportunity detail page. */
export interface OpportunityDetail extends OpportunityCard {
  shifts: ShiftView[];
}

/** Discover filters. */
export interface FeedFilters {
  text?: string;
  categories?: string[];
  org_ids?: number[];
  source_types?: string[];
  date_from?: string;
  date_to?: string;
  open_only?: boolean;
}

/** Filter choices. */
export interface FeedFacets {
  organizations: { id: number; name: string }[];
  categories: string[];
  source_types: string[];
}

/** A signup with its shift. */
export interface MySignup {
  id: number;
  status: SignupStatus;
  checked_in_at: string | null;
  shift: ShiftView;
}

/** ISO datetime range. */
export interface DateRange {
  from?: string;
  to?: string;
}

/** Result of a file save. */
export interface SaveResult {
  path: string | null;
  cancelled: boolean;
  /** Set only by the browser mock, which downloads the file instead. */
  content?: string | null;
}

/** Alert row. */
export interface AlertItem {
  id: number;
  kind: string;
  payload: {
    shift_id?: number;
    opportunity_id?: number;
    title?: string;
    org_name?: string;
    starts_at?: string;
    open_spots?: number;
  };
  created_at: string;
  read: boolean;
}

/** Hours totals. */
export interface HoursTotals {
  total: number;
  verified: number;
  self: number;
}

/** Goal with progress. */
export interface Goal {
  id: number;
  name: string;
  target_hours: number;
  due_date: string | null;
  earned: number;
  percent: number;
}

/** Volunteer home. */
export interface Dashboard {
  display_name: string;
  next_shifts: ShiftView[];
  hours: HoursTotals;
  goal_hours: number | null;
  goals: Goal[];
  suggestions: OpportunityCard[];
  alerts: AlertItem[];
}

/** Hours log row. */
export interface HoursEntry {
  id: number;
  date: string;
  hours: number;
  org_id: number | null;
  org_name: string | null;
  shift_id: number | null;
  shift_title: string | null;
  note: string | null;
  verification_method: VerificationMethod;
  verified_by: string | null;
  corrects_id: number | null;
  superseded: boolean;
  hash: string;
}

/** Ledger check result. */
export interface LedgerReport {
  ok: boolean;
  checked: number;
  broken_at_id: number | null;
}

/** Hours screen data. */
export interface HoursData {
  entries: HoursEntry[];
  totals: HoursTotals;
  goal_hours: number | null;
  ledger: LedgerReport;
}

/** Manual hours form. */
export interface ManualHoursInput {
  date: string;
  hours: number | string;
  org_id?: number;
  org_name?: string;
  shift_id?: number;
  note?: string;
}

/** Goal form. */
export interface GoalInput {
  id?: number;
  name: string;
  target_hours: number | string;
  due_date?: string;
}

/** Organizer event row. */
export interface OrgEvent {
  id: number;
  title: string;
  org_name: string;
  location_text: string | null;
  starts_on: string;
  ends_on: string;
  shift_count: number;
  capacity: number;
  filled: number;
}

/** Roster row. */
export interface RosterPerson {
  id: number;
  display_name: string;
  email: string | null;
  interests: string[];
  hours: number;
  signups: number;
  reliability: { score: number | null; attended: number; counted: number };
}

/** Organizer metrics. */
export interface OrgDashboard {
  upcoming_shifts: number;
  fill_rate: number | null;
  open_spots: number;
  /** Shifts within 72 hours projected to be under 80 percent full at start. */
  at_risk_count: number;
  no_show_rate: number | null;
  /** Up to five at-risk shifts, soonest first. */
  at_risk: ForecastRow[];
}

/** The understaffing forecast for one shift. */
export interface ForecastRow {
  shift_id: number;
  event_id: number | null;
  title: string;
  org_name: string;
  starts_at: string;
  capacity: number | null;
  filled: number;
  open_spots: number;
  hours_before: number;
  /** 0 to 1: projected share of capacity filled at the start. */
  projected_fill: number;
  at_risk: boolean;
  /** "history": from this organization's past shifts; "default": too little history. */
  basis: "history" | "default";
  history: number;
}

/** Why a person was matched to a shift (worded in the UI). */
export type MatchReason =
  | { code: "interest"; tags: string[] }
  | { code: "available" }
  | { code: "nearby"; km: number }
  | { code: "history"; attended: number };

/** One suggested volunteer for a shift. */
export interface MatchRow {
  user_id: number;
  display_name: string;
  email: string | null;
  /** 0 to 100. */
  score: number;
  reliability: { score: number | null; attended: number; counted: number };
  reasons: MatchReason[];
}

/** Matching result for a shift. */
export interface MatchResult {
  shift_id: number;
  /** False when the shift's signups live on an outside site. */
  can_assign: boolean;
  open_spots: number;
  matches: MatchRow[];
  excluded: { signed_up: number; conflict: number; age: number };
}

/**
 * The kiosk's automatic QR code for one event; ``qr`` is an image data: URI. ``opens_at`` is
 * null for events happening today, or the first shift's start when nothing is on today and
 * this is the next event's code instead.
 */
export interface EventQr {
  event_id: number;
  title: string;
  org_name: string;
  link: string;
  qr: string;
  opens_at: string | null;
}

/** What the check-in screen shows after a kiosk QR code is scanned. */
export interface CheckinInfo {
  event_id: number;
  title: string;
  org_name: string;
  location_text: string | null;
  shift: KioskRow | null;
}

/** Organization choice for forms. */
export interface OrgChoice {
  id: number;
  name: string;
}

/** One person on a shift, as the organizer sees it. */
export interface ShiftSignupRow {
  id: number;
  user_id: number;
  display_name: string;
  status: SignupStatus;
}

/** A shift inside an organizer event. */
export interface EventShift {
  id: number;
  role: string;
  category: string | null;
  min_age: number | null;
  starts_at: string;
  ends_at: string;
  capacity: number | null;
  filled: number | null;
  open_spots: number | null;
  /** False for shifts owned by a live connected site. */
  editable: boolean;
  source_label: string | null;
  /** Null for past shifts and shifts without a capacity. */
  forecast: ForecastRow | null;
  signups: ShiftSignupRow[];
}

/** An organizer event with its shifts. */
export interface EventDetail {
  id: number;
  title: string;
  description: string | null;
  location_text: string | null;
  org_id: number;
  org_name: string;
  starts_on: string;
  ends_on: string;
  shifts: EventShift[];
}

/** Event form values. */
export interface EventInput {
  id?: number;
  title: string;
  org_name: string;
  starts_on: string;
  ends_on: string;
  location_text?: string;
  description?: string;
}

/** Shift form values. */
export interface ShiftInput {
  id?: number;
  event_id?: number;
  role: string;
  starts_at: string;
  ends_at: string;
  capacity: number | string;
  min_age?: number | string | null;
}

/** A roster person's signup, for attendance. */
export interface PersonSignup {
  id: number;
  shift_id: number;
  title: string;
  org_name: string;
  starts_at: string;
  ends_at: string;
  status: SignupStatus;
  past: boolean;
}

/** A roster person in detail. */
export interface PersonDetail {
  id: number;
  display_name: string;
  email: string | null;
  interests: string[];
  reliability: { score: number | null; attended: number; counted: number };
  signups: PersonSignup[];
  hours: HoursEntry[];
  total_hours: number;
}

/** A row at the check-in kiosk. */
export interface KioskRow {
  signup_id: number;
  display_name: string;
  shift_title: string;
  org_name: string;
  starts_at: string;
  ends_at: string;
  status: SignupStatus;
  checked_in_at: string | null;
}

/** Methods exposed by the Python `Api` class, each returning an envelope. */
/** A help article's listing; `screens` are the routes it explains. */
export interface HelpArticle {
  slug: string;
  title: string;
  summary: string;
  screens: string[];
  body?: string;
}

export interface HelpHit extends HelpArticle {
  snippet: string;
  score: number;
}

export interface HelpAnswer {
  found: boolean;
  answer: string | null;
  article: HelpArticle | null;
  related: HelpHit[];
}

export type ChartKind = "bar" | "line" | "pie" | "table";

/** A report type the builder can offer, with its allowed group-bys and metrics. */
export interface ReportType {
  type: string;
  title: string;
  modes: Mode[];
  group_by: string[];
  metrics: string[];
  scoped: boolean;
  default_group: string;
  default_metric: string;
}

export interface ReportFilters {
  date_from: string | null;
  date_to: string | null;
  org_ids: number[];
  categories: string[];
  people: number[];
}

/** The JSON a preset stores; the backend fills defaults. */
export interface ReportSpec {
  type: string;
  group_by: string;
  metric: string;
  chart: ChartKind;
  scope: "me" | "all";
  filters: ReportFilters;
}

export type ReportSpecInput = Partial<Omit<ReportSpec, "filters">> & {
  type: string;
  filters?: Partial<ReportFilters>;
};

export interface ReportRow {
  key: string;
  label: string;
  values: Record<string, number | null>;
}

export interface ReportResult {
  spec: ReportSpec;
  title: string;
  group_label: string;
  metrics: string[];
  rates: string[];
  rows: ReportRow[];
  totals: Record<string, number | null>;
  filters_text: string[];
  generated_at: string;
}

export interface ReportPreset {
  id: number;
  name: string;
  spec: ReportSpec;
}

export interface RallyBridge {
  ping(): Promise<Envelope<string>>;
  get_app_state(): Promise<Envelope<AppState>>;
  set_mode(mode: Mode): Promise<Envelope<Settings>>;
  get_settings(): Promise<Envelope<Settings>>;
  update_settings(patch: Partial<Settings>): Promise<Envelope<Settings>>;
  load_demo_data(): Promise<Envelope<boolean>>;
  reset_demo_data(): Promise<Envelope<boolean>>;
  send_test_event(): Promise<Envelope<boolean>>;
  open_external(url: string): Promise<Envelope<boolean>>;
  pick_file(kind: "csv" | "ics" | "backup"): Promise<Envelope<string | null>>;
  get_profile(): Promise<Envelope<Profile | null>>;
  save_profile(data: SetupData): Promise<Envelope<Profile>>;
  complete_setup(data: SetupData): Promise<Envelope<Profile>>;
  list_connector_types(): Promise<Envelope<ConnectorType[]>>;
  list_sources(): Promise<Envelope<Source[]>>;
  preview_csv(path: string): Promise<Envelope<CsvPreview>>;
  add_source(type: string, config: Record<string, unknown>): Promise<Envelope<Source>>;
  remove_source(id: number): Promise<Envelope<boolean>>;
  sync_source(id: number): Promise<Envelope<SyncResult>>;
  sync_all(): Promise<Envelope<SyncResult[]>>;
  get_source_health(id: number): Promise<Envelope<SourceHealth>>;
  repair_source(
    id: number,
    config: Record<string, unknown>,
  ): Promise<Envelope<{ source: SourceHealth; sync: SyncResult; fixed: boolean }>>;
  get_dashboard(): Promise<Envelope<Dashboard>>;
  get_feed_facets(): Promise<Envelope<FeedFacets>>;
  search_opportunities(filters?: FeedFilters): Promise<Envelope<OpportunityCard[]>>;
  get_opportunity(id: number): Promise<Envelope<OpportunityDetail>>;
  list_my_signups(range?: DateRange): Promise<Envelope<MySignup[]>>;
  record_signup(
    shiftId: number,
    confirmConflict?: boolean,
  ): Promise<Envelope<{ id: number; status: SignupStatus; shift: ShiftView }>>;
  cancel_signup(id: number): Promise<Envelope<{ id: number; status: SignupStatus }>>;
  check_conflicts(shiftId: number): Promise<Envelope<ShiftBrief[]>>;
  export_calendar(range?: DateRange | null, shiftIds?: number[]): Promise<Envelope<SaveResult>>;
  list_hours(filters?: Record<string, unknown>): Promise<Envelope<HoursData>>;
  add_manual_hours(entry: ManualHoursInput): Promise<Envelope<HoursEntry>>;
  correct_hours(
    id: number,
    data: { hours: number | string; note: string },
  ): Promise<Envelope<HoursEntry>>;
  verify_ledger(): Promise<Envelope<LedgerReport>>;
  get_goals(): Promise<Envelope<Goal[]>>;
  save_goal(goal: GoalInput): Promise<Envelope<Goal>>;
  delete_goal(id: number): Promise<Envelope<boolean>>;
  list_events(): Promise<Envelope<OrgEvent[]>>;
  list_roster(filters?: { text?: string }): Promise<Envelope<RosterPerson[]>>;
  get_org_dashboard(): Promise<Envelope<OrgDashboard>>;
  list_orgs(): Promise<Envelope<OrgChoice[]>>;
  get_event(id: number): Promise<Envelope<EventDetail>>;
  save_event(data: EventInput): Promise<Envelope<EventDetail>>;
  duplicate_event(id: number, days?: number): Promise<Envelope<EventDetail>>;
  save_shift(data: ShiftInput): Promise<Envelope<EventDetail>>;
  import_sheet(
    type: string,
    config: Record<string, unknown>,
  ): Promise<Envelope<{ source: Source; sync: SyncResult }>>;
  get_person(id: number): Promise<Envelope<PersonDetail>>;
  mark_attendance(
    signupId: number,
    status: "attended" | "no_show",
  ): Promise<Envelope<PersonDetail>>;
  verify_hours(entryId: number): Promise<Envelope<PersonDetail>>;
  get_forecast(eventId: number): Promise<Envelope<ForecastRow[]>>;
  suggest_volunteers(shiftId: number): Promise<Envelope<MatchResult>>;
  assign_volunteer(
    shiftId: number,
    userId: number,
  ): Promise<Envelope<{ signup_id: number; filled: number }>>;
  kiosk_qr_codes(): Promise<Envelope<EventQr[]>>;
  get_checkin(eventId: number): Promise<Envelope<CheckinInfo>>;
  self_check_in(eventId: number): Promise<Envelope<KioskRow>>;
  take_launch_route(): Promise<Envelope<string | null>>;
  kiosk_search(text?: string): Promise<Envelope<KioskRow[]>>;
  kiosk_check_in(signupId: number): Promise<Envelope<KioskRow>>;
  kiosk_undo(signupId: number): Promise<Envelope<KioskRow>>;
  set_demo_mode(enabled: boolean): Promise<Envelope<boolean>>;
  backup_data(password: string): Promise<Envelope<SaveResult>>;
  restore_data(
    password: string,
    path?: string | null,
  ): Promise<Envelope<{ restored: boolean; cancelled: boolean; previous_copy?: string }>>;
  get_diagnostics(): Promise<Envelope<{ text: string }>>;
  list_help_articles(): Promise<Envelope<HelpArticle[]>>;
  get_help_article(slug: string): Promise<Envelope<HelpArticle>>;
  search_help(text: string): Promise<Envelope<HelpHit[]>>;
  ask_help(question: string): Promise<Envelope<HelpAnswer>>;
  report_catalog(): Promise<Envelope<ReportType[]>>;
  run_report(spec: ReportSpecInput): Promise<Envelope<ReportResult>>;
  list_report_presets(): Promise<Envelope<ReportPreset[]>>;
  save_report_preset(
    name: string,
    spec: ReportSpecInput,
    presetId?: number | null,
  ): Promise<Envelope<ReportPreset>>;
  delete_report_preset(presetId: number): Promise<Envelope<null>>;
  export_report(spec: ReportSpecInput, fmt: "csv" | "pdf"): Promise<Envelope<SaveResult>>;
  export_service_letter(filters?: {
    date_from?: string | null;
    date_to?: string | null;
  }): Promise<Envelope<SaveResult>>;
}

/** Event pushed from Python through `window.__rallyEmit`. */
export interface RallyEvent {
  name: string;
  payload: Record<string, unknown>;
}
