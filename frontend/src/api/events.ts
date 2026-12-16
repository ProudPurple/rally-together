import type { RallyEvent } from "./types";

type Listener = (event: RallyEvent) => void;
const listeners = new Set<Listener>();

declare global {
  interface Window {
    __rallyEmit?: (event: RallyEvent) => void;
  }
}

/** Entry point Python calls with `window.evaluate_js("window.__rallyEmit(...)")`. */
export function emit(event: RallyEvent): void {
  listeners.forEach((listener) => listener(event));
}

window.__rallyEmit = emit;

/** Subscribe to pushed events; returns an unsubscribe function. */
export function onRallyEvent(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
