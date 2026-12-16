import i18n from "../i18n";

const locale = () => (i18n.language === "es" ? "es-US" : "en-US");

/** "Sat, Jan 9" in the user's local time. */
export function formatDay(iso: string): string {
  return new Intl.DateTimeFormat(locale(), {
    weekday: "short",
    month: "short",
    day: "numeric",
  }).format(new Date(iso));
}

/** "9:00 AM" in local time. */
export function formatTime(iso: string): string {
  return new Intl.DateTimeFormat(locale(), { hour: "numeric", minute: "2-digit" }).format(
    new Date(iso),
  );
}

/** "Sat, Jan 9, 9:00 AM - 12:00 PM". */
export function formatShift(startIso: string, endIso: string): string {
  return `${formatDay(startIso)}, ${formatTime(startIso)} - ${formatTime(endIso)}`;
}

/** A plain YYYY-MM-DD date string as "Jan 9, 2027" (no timezone shift). */
export function formatDate(isoDate: string): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Intl.DateTimeFormat(locale(), {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(y ?? 0, (m ?? 1) - 1, d ?? 1));
}

/** "5 minutes ago" style relative time. */
export function formatRelative(iso: string): string {
  const diff = (new Date(iso).getTime() - Date.now()) / 1000;
  const rtf = new Intl.RelativeTimeFormat(locale(), { numeric: "auto" });
  const abs = Math.abs(diff);
  if (abs < 3600) return rtf.format(Math.round(diff / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), "hour");
  return rtf.format(Math.round(diff / 86400), "day");
}

/** Today's date as YYYY-MM-DD in local time. */
export function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Local-midnight Date for a day offset from `base`. */
export function addDays(base: Date, days: number): Date {
  const d = new Date(base);
  d.setDate(d.getDate() + days);
  return d;
}

/** Local YYYY-MM-DD key for a Date. */
export function dayKey(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** ISO time to the value a `datetime-local` input expects, in the user's time zone. */
export function toLocalInput(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** A `datetime-local` value back to ISO (UTC) for the bridge; empty stays empty. */
export function fromLocalInput(value: string): string {
  return value ? new Date(value).toISOString() : "";
}
