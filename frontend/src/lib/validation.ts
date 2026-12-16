/**
 * Live format checks mirrored from backend/services/validation.py. They return the same
 * rule codes, and the messages live in en.json under `errors.<CODE>`, so the UI and the
 * backend say the same thing. The backend always re-checks; this is only for fast feedback.
 */
import { todayIso } from "./format";

/** A failed check: rule code plus interpolation values for the message. */
export interface FieldError {
  code: string;
  values?: Record<string, string | number>;
}

export type Check = (value: string) => FieldError | null;

/** Required non-blank text. */
export const required: Check = (v) => (v.trim() ? null : { code: "REQUIRED" });

/** Text no longer than `max`. */
export const maxLength =
  (max: number): Check =>
  (v) =>
    v.length > max ? { code: "TOO_LONG" } : null;

/** Empty or a plausible email address. */
export const email: Check = (v) =>
  !v || /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v) ? null : { code: "EMAIL_FORMAT" };

/** A full https:// URL. */
export const httpsUrl: Check = (v) => {
  let url: URL;
  try {
    url = new URL(v.trim());
  } catch {
    return { code: "URL_FORMAT" };
  }
  return url.protocol === "https:" ? null : { code: "URL_SCHEME" };
};

/** Hours between 0.25 and 24. */
export const hours: Check = (v) => {
  const n = Number(v);
  if (v.trim() === "" || Number.isNaN(n)) return { code: "NUMBER_FORMAT" };
  return n < 0.25 || n > 24 ? { code: "HOURS_RANGE" } : null;
};

/** Goal hours between 1 and 2000. */
export const goalHours: Check = (v) => {
  const n = Number(v);
  if (v.trim() === "" || Number.isNaN(n)) return { code: "NUMBER_FORMAT" };
  return n < 1 || n > 2000 ? { code: "GOAL_RANGE" } : null;
};

/** Empty or a birth year giving an age of 5 to 110. */
export const birthYear: Check = (v) => {
  if (!v) return null;
  const n = Number(v);
  const year = new Date().getFullYear();
  if (!Number.isInteger(n) || n < year - 110 || n > year - 5)
    return { code: "YEAR_RANGE", values: { min: year - 110, max: year - 5 } };
  return null;
};

/** A valid date that is not in the future. */
export const pastDate: Check = (v) => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(v)) return { code: "DATE_FORMAT" };
  return v > todayIso() ? { code: "HOURS_IN_FUTURE" } : null;
};

/** Empty or a date in the future. */
export const futureDate: Check = (v) => {
  if (!v) return null;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(v)) return { code: "DATE_FORMAT" };
  return v <= todayIso() ? { code: "GOAL_DATE_PAST" } : null;
};

/** A whole-number shift capacity from 1 to 500. */
export const capacity: Check = (v) => {
  const n = Number(v);
  if (v.trim() === "" || Number.isNaN(n)) return { code: "NUMBER_FORMAT" };
  return !Number.isInteger(n) || n < 1 || n > 500 ? { code: "CAPACITY_RANGE" } : null;
};

/** Empty or a whole-number minimum age from 0 to 99. */
export const minAge: Check = (v) => {
  if (!v) return null;
  const n = Number(v);
  return !Number.isInteger(n) || n < 0 || n > 99 ? { code: "AGE_RANGE" } : null;
};

/** A date or date-time value is present. */
export const dateValue: Check = (v) =>
  v && !Number.isNaN(new Date(v).getTime()) ? null : { code: "DATE_FORMAT" };

/** Meaning check: a shift ends after it starts and lasts no more than 24 hours. */
export function shiftTimes(start: string, end: string): FieldError | null {
  const a = new Date(start).getTime();
  const b = new Date(end).getTime();
  if (Number.isNaN(a) || Number.isNaN(b)) return null;
  if (b <= a) return { code: "SHIFT_END_BEFORE_START" };
  return b - a > 24 * 3_600_000 ? { code: "SHIFT_TOO_LONG" } : null;
}

/** Meaning check: a date range starts on or before it ends. */
export function dateRange(start: string, end: string): FieldError | null {
  return start && end && start > end ? { code: "RANGE_START_AFTER_END" } : null;
}

/** Run checks in order and return the first failure. */
export function validate(value: string, ...checks: Check[]): FieldError | null {
  for (const check of checks) {
    const result = check(value);
    if (result) return result;
  }
  return null;
}
