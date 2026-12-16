import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { TourContext } from "../hooks/useTour";
import { Button } from "./ui";

/** One tour stop: the `data-tour` anchor it points at (none = centered) and its text keys. */
interface Step {
  anchor: string | null;
  key: string;
}

const STEPS: Step[] = [
  { anchor: null, key: "welcome" },
  { anchor: "nav", key: "nav" },
  { anchor: "mode", key: "mode" },
  { anchor: "main", key: "main" },
  { anchor: "help", key: "help" },
  { anchor: "settings", key: "settings" },
  { anchor: null, key: "done" },
];

const GAP = 14;
const CARD_W = 340;

/**
 * Guided tour: a non-blocking card anchored to real elements marked with `data-tour`, with
 * the element outlined and the rest of the screen dimmed. Keyboard: focus moves to the card,
 * Escape skips, buttons go back and forward. `onFinish` runs when it ends or is skipped.
 */
export function TourProvider({
  children,
  autoStart,
  onFinish,
}: {
  children: React.ReactNode;
  autoStart: boolean;
  onFinish: () => void;
}) {
  const { t } = useTranslation();
  const [step, setStep] = useState<number | null>(null);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const card = useRef<HTMLDivElement>(null);
  const returnFocus = useRef<HTMLElement | null>(null);
  const started = useRef(false);

  const start = useCallback(() => {
    returnFocus.current = document.activeElement as HTMLElement | null;
    setStep(0);
  }, []);
  const end = useCallback(() => {
    setStep(null);
    onFinish();
    returnFocus.current?.focus?.();
  }, [onFinish]);

  useEffect(() => {
    if (autoStart && !started.current) {
      started.current = true;
      const id = window.setTimeout(start, 400);
      return () => window.clearTimeout(id);
    }
  }, [autoStart, start]);

  const current = step === null ? null : STEPS[step];
  // Measure the anchor after each step change and when the window resizes.
  useLayoutEffect(() => {
    if (!current) return;
    const measure = () => {
      const el = current.anchor
        ? document.querySelector<HTMLElement>(`[data-tour="${current.anchor}"]`)
        : null;
      el?.scrollIntoView?.({ block: "nearest" });
      setRect(el ? el.getBoundingClientRect() : null);
    };
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, [current]);

  useEffect(() => {
    if (current) card.current?.focus();
  }, [current]);

  useEffect(() => {
    if (!current) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        end();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [current, end]);

  let position: React.CSSProperties = {
    top: "50%",
    left: "50%",
    transform: "translate(-50%, -50%)",
  };
  if (rect) {
    const roomRight = window.innerWidth - rect.right > CARD_W + GAP * 2;
    position = roomRight
      ? { top: Math.max(GAP, Math.min(rect.top, window.innerHeight - 260)), left: rect.right + GAP }
      : {
          top: Math.min(rect.bottom + GAP, window.innerHeight - 260),
          left: Math.max(GAP, Math.min(rect.left, window.innerWidth - CARD_W - GAP)),
        };
  }

  return (
    <TourContext.Provider value={{ start }}>
      {children}
      {current && step !== null && (
        <div className="fixed inset-0 z-40" data-testid="tour">
          {rect ? (
            <div
              aria-hidden="true"
              className="pointer-events-none fixed rounded-xl ring-4 ring-bright"
              style={{
                top: rect.top - 6,
                left: rect.left - 6,
                width: rect.width + 12,
                height: rect.height + 12,
                boxShadow: "0 0 0 9999px rgb(10 18 30 / 0.45)",
              }}
            />
          ) : (
            <div aria-hidden="true" className="fixed inset-0 bg-[rgb(10_18_30/0.45)]" />
          )}
          <div
            ref={card}
            role="dialog"
            aria-labelledby="tour-title"
            aria-describedby="tour-body"
            tabIndex={-1}
            className="fixed rounded-lg border border-line bg-surface p-5 text-ink shadow-card"
            style={{ ...position, width: CARD_W }}
          >
            <p className="mb-1 text-xs font-semibold tracking-wide text-muted uppercase">
              {t("tour.progress", { n: step + 1, total: STEPS.length })}
            </p>
            <h2 id="tour-title" className="mb-2 text-2xl">
              {t(`tour.${current.key}.title`)}
            </h2>
            <p id="tour-body" className="mb-4 text-ink">
              {t(`tour.${current.key}.body`)}
            </p>
            <div className="flex items-center justify-between gap-2">
              {step < STEPS.length - 1 ? (
                <Button variant="ghost" size="sm" onClick={end}>
                  {t("tour.skip")}
                </Button>
              ) : (
                <span />
              )}
              <div className="flex gap-2">
                {step > 0 && (
                  <Button variant="secondary" size="sm" onClick={() => setStep(step - 1)}>
                    {t("common.back")}
                  </Button>
                )}
                {step < STEPS.length - 1 ? (
                  <Button size="sm" onClick={() => setStep(step + 1)}>
                    {t("common.next")}
                  </Button>
                ) : (
                  <Button size="sm" onClick={end}>
                    {t("common.finish")}
                  </Button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </TourContext.Provider>
  );
}
