import { describe, expect, it } from "vitest";
import { addDays, dayKey } from "./format";
import * as v from "./validation";

const code = (e: v.FieldError | null) => e?.code ?? null;

describe("client format checks mirror the backend rule codes", () => {
  it("checks hours range and number format", () => {
    expect(code(v.hours("0.1"))).toBe("HOURS_RANGE");
    expect(code(v.hours("25"))).toBe("HOURS_RANGE");
    expect(code(v.hours("abc"))).toBe("NUMBER_FORMAT");
    expect(v.hours("2.5")).toBeNull();
  });
  it("checks email, url and required", () => {
    expect(code(v.email("nope"))).toBe("EMAIL_FORMAT");
    expect(v.email("")).toBeNull();
    expect(code(v.httpsUrl("not a url"))).toBe("URL_FORMAT");
    expect(code(v.httpsUrl("http://x.org"))).toBe("URL_SCHEME");
    expect(code(v.required("  "))).toBe("REQUIRED");
    expect(code(v.maxLength(3)("abcd"))).toBe("TOO_LONG");
  });
  it("checks dates", () => {
    const tomorrow = dayKey(addDays(new Date(), 1));
    expect(code(v.pastDate(tomorrow))).toBe("HOURS_IN_FUTURE");
    expect(code(v.futureDate(dayKey(new Date())))).toBe("GOAL_DATE_PAST");
    expect(v.futureDate(tomorrow)).toBeNull();
    expect(code(v.pastDate("2027-1-1"))).toBe("DATE_FORMAT");
  });
  it("returns the first failing check", () => {
    expect(code(v.validate("", v.required, v.httpsUrl))).toBe("REQUIRED");
  });
});
