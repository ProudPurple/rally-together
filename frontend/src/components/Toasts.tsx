import { useCallback, useMemo, useState, type ReactNode } from "react";
import { ToastContext, type Toast, type ToastTone } from "./toastContext";
import { useTranslation } from "react-i18next";
import { Icon, type IconName } from "./Icon";

const TONE_CLASS: Record<ToastTone, string> = {
  info: "border-accent",
  ok: "border-ok",
  warn: "border-warn",
  error: "border-danger",
};
const TONE_ICON: Record<ToastTone, IconName> = {
  info: "info",
  ok: "check",
  warn: "alert",
  error: "alert",
};

/** Holds toasts and renders them in an aria-live region so screen readers hear them. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const [toasts, setToasts] = useState<Toast[]>([]);
  const dismiss = useCallback(
    (id: number) => setToasts((all) => all.filter((x) => x.id !== id)),
    [],
  );
  const push = useCallback(
    (toast: Omit<Toast, "id">) => {
      const id = Date.now() + Math.random();
      setToasts((all) => [...all.slice(-3), { ...toast, id }]);
      window.setTimeout(() => dismiss(id), toast.tone === "error" ? 10000 : 6000);
    },
    [dismiss],
  );
  const value = useMemo(() => push, [push]);
  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        role="status"
        className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-80 flex-col gap-2"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className={`pointer-events-auto rounded-lg border-l-4 bg-surface p-3 text-ink shadow-lg ${TONE_CLASS[toast.tone]}`}
          >
            <div className="flex items-start justify-between gap-2">
              <p className="flex items-center gap-2 font-semibold">
                <Icon name={TONE_ICON[toast.tone]} />
                {toast.title}
              </p>
              <button
                className="grid h-7 w-7 place-items-center rounded-full text-muted hover:bg-sunken hover:text-ink"
                aria-label={t("common.close")}
                onClick={() => dismiss(toast.id)}
              >
                <Icon name="close" />
              </button>
            </div>
            {toast.body && <p className="text-sm text-muted">{toast.body}</p>}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
