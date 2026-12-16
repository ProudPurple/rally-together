import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { api } from "../../api/client";
import type { KioskRow } from "../../api/types";
import { Icon } from "../../components/Icon";
import { Button, ErrorState, Loading, PageHeader } from "../../components/ui";
import { useErrorToast } from "../../hooks/useApp";
import { useToast } from "../../hooks/useToast";
import { formatDay, formatTime } from "../../lib/format";

/**
 * Check-in kiosk: big type for a shared screen at the door. Volunteers type part of their
 * name and press Check in, or scan the event's QR code to check themselves in on their own
 * Rally Together; either way their hours are verified on the spot. Undo reverses the last one.
 */
export default function Kiosk() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const toast = useToast();
  const errorToast = useErrorToast();
  const [text, setText] = useState("");
  const [last, setLast] = useState<KioskRow | null>(null);
  const [welcome, setWelcome] = useState("");
  const [full, setFull] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["kiosk", text],
    queryFn: () => api.kiosk_search(text),
  });
  useEffect(() => input.current?.focus(), []);

  const refresh = () =>
    ["kiosk", "hours", "dashboard", "event", "person", "roster"].forEach(
      (k) => void qc.invalidateQueries({ queryKey: [k] }),
    );
  const checkIn = useMutation({
    mutationFn: (id: number) => api.kiosk_check_in(id),
    onSuccess: (row) => {
      setLast(row);
      setWelcome(t("org.kioskWelcome", { name: row.display_name }));
      setText("");
      refresh();
      input.current?.focus();
    },
    onError: errorToast,
  });
  const undo = useMutation({
    mutationFn: (id: number) => api.kiosk_undo(id),
    onSuccess: (row) => {
      toast({ tone: "info", title: t("org.kioskUndone", { name: row.display_name }) });
      setLast(null);
      setWelcome("");
      refresh();
    },
    onError: errorToast,
  });

  return (
    <div className={full ? "fixed inset-0 z-50 overflow-y-auto bg-page p-10" : ""}>
      <PageHeader
        title={t("org.kioskTitle")}
        actions={
          <>
            {last && (
              <Button
                variant="secondary"
                onClick={() => undo.mutate(last.signup_id)}
                disabled={undo.isPending}
              >
                {t("org.kioskUndo")}
              </Button>
            )}
            <Button variant="secondary" onClick={() => setFull((f) => !f)} aria-pressed={full}>
              {full ? t("org.kioskExit") : t("org.kioskEnter")}
            </Button>
          </>
        }
      />
      <p
        role="status"
        aria-live="polite"
        className={
          welcome
            ? "mb-6 flex items-center gap-3 rounded-lg bg-ok-soft p-5 text-2xl font-semibold text-ok"
            : "sr-only"
        }
      >
        {welcome && <Icon name="check" className="h-8 w-8" strokeWidth={2.5} />}
        {welcome}
      </p>
      <EventQrCodes />
      <label htmlFor="kiosk-search" className="mb-2 block text-2xl font-semibold">
        {t("org.kioskSearch")}
      </label>
      <p className="mb-3 text-lg text-muted">{t("org.kioskHelp")}</p>
      <input
        id="kiosk-search"
        ref={input}
        type="search"
        autoComplete="off"
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          setWelcome("");
        }}
        className="mb-6 w-full max-w-2xl rounded-xl border-2 border-field bg-surface px-5 py-4 text-2xl text-ink"
      />
      {isLoading ? (
        <Loading />
      ) : error || !data ? (
        <ErrorState error={error} onRetry={() => void refetch()} />
      ) : data.length === 0 ? (
        <p className="text-xl text-muted">{t("org.kioskNone")}</p>
      ) : (
        <ul className="grid gap-3 lg:grid-cols-2">
          {data.map((row) => (
            <li
              key={row.signup_id}
              className="flex items-center justify-between gap-4 rounded-xl border border-line bg-surface p-5 shadow-card"
            >
              <div>
                <p className="text-2xl font-semibold">{row.display_name}</p>
                <p className="text-lg text-muted">
                  {row.shift_title}, {formatTime(row.starts_at)} - {formatTime(row.ends_at)}
                </p>
              </div>
              {row.status === "attended" ? (
                <span className="flex items-center gap-2 text-lg font-semibold text-ok">
                  <Icon name="check" className="h-6 w-6" strokeWidth={2.5} />
                  {t("org.kioskChecked")}
                </span>
              ) : (
                <Button
                  className="shrink-0 px-8 py-4 text-xl whitespace-nowrap"
                  onClick={() => checkIn.mutate(row.signup_id)}
                  disabled={checkIn.isPending}
                  aria-label={`${t("org.kioskCheckIn")}: ${row.display_name}`}
                >
                  {t("org.kioskCheckIn")}
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/**
 * One QR code per event happening today, made automatically. Each holds a
 * rallytogether:// link that opens the app's check-in screen for that event. When nothing is
 * on today it shows the next event's code with the day check-in opens, so the panel never
 * disappears and organizers can print the code ahead (it never changes).
 */
function EventQrCodes() {
  const { t } = useTranslation();
  const { data } = useQuery({ queryKey: ["kiosk", "qr"], queryFn: () => api.kiosk_qr_codes() });
  if (!data || data.length === 0) return null;
  const opensAt = data[0]?.opens_at ?? null;
  return (
    <section
      aria-labelledby="kiosk-qr-h"
      className="mb-8 rounded-xl border border-line bg-surface p-5 shadow-card"
    >
      <h2 id="kiosk-qr-h" className="text-2xl font-semibold">
        {opensAt ? t("kiosk.qrNextTitle") : t("kiosk.qrTitle")}
      </h2>
      <p className="mb-4 text-lg text-muted">
        {opensAt
          ? t("kiosk.qrNextHelp", { when: `${formatDay(opensAt)}, ${formatTime(opensAt)}` })
          : t("kiosk.qrHelp")}
      </p>
      <ul className="flex flex-wrap justify-center gap-10">
        {data.map((q) => (
          <li key={q.event_id}>
            <figure className="flex flex-col items-center gap-2">
              <img
                src={q.qr}
                alt={t("kiosk.qrAlt", { title: q.title })}
                className="h-80 w-80 rounded-lg border border-line bg-white p-3"
              />
              <figcaption className="text-center">
                <span className="block text-lg font-semibold">{q.title}</span>
                <span className="block text-sm text-muted">{q.org_name}</span>
              </figcaption>
            </figure>
          </li>
        ))}
      </ul>
    </section>
  );
}
