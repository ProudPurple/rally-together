import { afterEach, describe, expect, it } from "vitest";
import { api, ApiError, resetBridgeForTests, unwrap } from "./client";
import { mockBridge } from "./mock";

describe("unwrap", () => {
  it("returns data from an ok envelope", () => {
    expect(unwrap({ ok: true, data: 42 })).toBe(42);
  });

  it("throws a typed ApiError from an error envelope", () => {
    const run = () =>
      unwrap({ ok: false, error: { code: "VALIDATION", message: "Bad hours", field: "hours" } });
    expect(run).toThrow(ApiError);
    try {
      run();
    } catch (e) {
      expect((e as ApiError).field).toBe("hours");
    }
  });
});

describe("bridge selection", () => {
  afterEach(() => {
    window.pywebview = { api: mockBridge };
    resetBridgeForTests();
  });

  it("uses the real bridge when pywebview is present", async () => {
    window.pywebview = { api: { ...mockBridge, ping: async () => ({ ok: true, data: "pong" }) } };
    resetBridgeForTests();
    expect(await api.ping()).toBe("pong");
  });

  it("falls back to the mock in a plain browser", async () => {
    delete window.pywebview;
    resetBridgeForTests();
    expect(await api.ping()).toBe("pong (mock)");
  });

  it("carries conflict details on errors", async () => {
    resetBridgeForTests();
    window.pywebview = {
      api: {
        ...mockBridge,
        record_signup: async () => ({
          ok: false,
          error: {
            code: "SHIFT_CONFLICT",
            message: "x",
            field: "shift_id",
            details: { conflicts: [] },
          },
        }),
      },
    };
    await expect(api.record_signup(1)).rejects.toMatchObject({
      code: "SHIFT_CONFLICT",
      details: { conflicts: [] },
    });
  });
});
