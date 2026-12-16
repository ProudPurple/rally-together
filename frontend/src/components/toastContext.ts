import { createContext } from "react";

export type ToastTone = "info" | "ok" | "warn" | "error";
export interface Toast {
  id: number;
  title: string;
  body?: string;
  tone: ToastTone;
}

/** Context holding the push-toast function (see ToastProvider). */
export const ToastContext = createContext<(t: Omit<Toast, "id">) => void>(() => undefined);
