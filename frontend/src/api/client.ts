import { mockBridge } from "./mock";
import type { ApiErrorBody, Envelope, RallyBridge } from "./types";

declare global {
  interface Window {
    pywebview?: { api: RallyBridge };
  }
}

/** Thrown when a bridge call returns `{ok: false}`; carries the typed error body. */
export class ApiError extends Error {
  readonly code: string;
  readonly field: string | null;
  readonly details: ApiErrorBody["details"];

  constructor(body: ApiErrorBody) {
    super(body.message);
    this.name = "ApiError";
    this.code = body.code;
    this.field = body.field;
    this.details = body.details;
  }
}

const BRIDGE_WAIT_MS = 1500;
let bridgePromise: Promise<RallyBridge> | null = null;

/**
 * Resolve the real pywebview bridge, or the mock when running in a plain browser.
 * pywebview injects `window.pywebview.api` shortly after load and fires `pywebviewready`.
 */
function getBridge(): Promise<RallyBridge> {
  bridgePromise ??= new Promise((resolve) => {
    if (window.pywebview?.api) {
      resolve(window.pywebview.api);
      return;
    }
    const timer = window.setTimeout(() => resolve(mockBridge), BRIDGE_WAIT_MS);
    window.addEventListener(
      "pywebviewready",
      () => {
        window.clearTimeout(timer);
        resolve(window.pywebview?.api ?? mockBridge);
      },
      { once: true },
    );
  });
  return bridgePromise;
}

/** True once we know the UI is talking to the mock (plain browser). */
export async function usingMock(): Promise<boolean> {
  return (await getBridge()) === mockBridge;
}

/** Unwrap an envelope: return `data` or throw an `ApiError`. */
export function unwrap<T>(envelope: Envelope<T>): T {
  if (envelope.ok) return envelope.data;
  throw new ApiError(envelope.error);
}

type Data<R> = R extends Promise<Envelope<infer T>> ? T : never;
type Client = {
  [K in keyof RallyBridge]: (
    ...args: Parameters<RallyBridge[K]>
  ) => Promise<Data<ReturnType<RallyBridge[K]>>>;
};

/** The only way React talks to Python: every bridge method, returning unwrapped data. */
export const api = new Proxy({} as Client, {
  get(_target, name: string) {
    return async (...args: unknown[]) => {
      const bridge = await getBridge();
      const method = bridge[name as keyof RallyBridge] as (
        ...a: unknown[]
      ) => Promise<Envelope<unknown>>;
      return unwrap(await method.apply(bridge, args));
    };
  },
});

/** Test hook: forget the cached bridge so each test can choose real or mock. */
export function resetBridgeForTests(): void {
  bridgePromise = null;
}
