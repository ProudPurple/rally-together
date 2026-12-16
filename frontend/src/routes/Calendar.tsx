import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { MySignup } from "../api/types";
import { SourceDot } from "../components/badges";
import { sourceColor } from "../lib/sourceColor";
import { Icon } from "../components/Icon";
import { Button, EmptyState, ErrorState, Loading, PageHeader } from "../components/ui";
import { buttonClass } from "../components/buttonClass";
import { addDays, dayKey, formatTime } from "../lib/format";
import i18n from "../i18n";

function startOfWeek(d: Date): Date {
  const s = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  s.setDate(s.getDate() - s.getDay());
  return s;
}

/** Whole weeks covering the month that contains `anchor`. */
function monthRange(anchor: Date): [Date, Date] {
  const first = new Date(anchor.getFullYear(), anchor.getMonth(), 1);
  const lastOfMonth = new Date(anchor.getFullYear(), anchor.getMonth() + 1, 0);
  return [startOfWeek(first), addDays(startOfWeek(lastOfMonth), 7)];
}
function ShiftChip({ s }: { s: MySignup }) {
  const { t } = useTranslation();
  const clash = s.shift.conflicts[0];
  return (
    <Link
      to={`/opportunity/${s.shift.opportunity_id}`}
      className={`src-chip block rounded-md px-1.5 py-1 text-sm text-white hover:brightness-110 ${clash ? "outline-2 outline-offset-1 outline-danger" : ""}`}
      style={{ background: sourceColor(s.shift.source_type) }}
    >
      <span className="block min-w-0">
        <span className="tabular font-semibold">{formatTime(s.shift.starts_at)}</span>{" "}
        {s.shift.title}
        {s.status === "attended" && <span> ({t("status.attended")})</span>}
        {clash && (
          <span className="mt-0.5 block rounded-sm bg-surface px-1 font-medium text-danger">
            <Icon name="alert" className="mr-1 h-3.5 w-3.5" />
            {t("calendar.conflict")}: {t("calendar.conflictWith", { title: clash.title })}
          </span>
        )}
      </span>
    </Link>
  );
}

/** My calendar: a month view of the volunteer's shifts, with conflict highlights. */
export default function Calendar() {
  const { t } = useTranslation();
  const [anchor, setAnchor] = useState(() => new Date());
  const [start, end] = useMemo(() => monthRange(anchor), [anchor]);
  const range = { from: start.toISOString(), to: end.toISOString() };
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["signups", range],
    queryFn: () => api.list_my_signups(range),
  });

  const byDay = useMemo(() => {
    const map = new Map<string, MySignup[]>();
    (data ?? [])
      .filter((s) => s.status !== "cancelled")
      .forEach((s) => {
        const key = dayKey(new Date(s.shift.starts_at));
        map.set(key, [...(map.get(key) ?? []), s]);
      });
    return map;
  }, [data]);

  const days = Array.from(
    { length: Math.round((end.getTime() - start.getTime()) / 86_400_000) },
    (_, i) => addDays(start, i),
  );
  const loc = i18n.language === "es" ? "es-US" : "en-US";
  const periodLabel = new Intl.DateTimeFormat(loc, { month: "long", year: "numeric" }).format(
    anchor,
  );
  const move = (dir: number) => setAnchor((d) => new Date(d.getFullYear(), d.getMonth() + dir, 1));
  const todayKey = dayKey(new Date());
  const sourceTypes = [...new Set((data ?? []).map((s) => s.shift.source_type))].sort();

  return (
    <>
      <PageHeader title={t("calendar.title")} />
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => move(-1)}
            aria-label={t("calendar.prev")}
          >
            <Icon name="chevronLeft" />
          </Button>
          <Button variant="secondary" size="sm" onClick={() => setAnchor(new Date())}>
            {t("calendar.today")}
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => move(1)}
            aria-label={t("calendar.next")}
          >
            <Icon name="chevronRight" />
          </Button>
          <h2 className="ml-2 text-xl" aria-live="polite">
            {periodLabel}
          </h2>
        </div>
        {sourceTypes.length > 0 && (
          <ul aria-label={t("calendar.legend")} className="flex flex-wrap gap-x-4 gap-y-1">
            {sourceTypes.map((type) => (
              <li key={type} className="flex items-center gap-1.5 text-sm text-ink">
                <SourceDot type={type} />
                {t(`sourceTypes.${type}`, { defaultValue: type })}
              </li>
            ))}
          </ul>
        )}
      </div>
      {isLoading ? (
        <Loading />
      ) : error ? (
        <ErrorState error={error} onRetry={() => void refetch()} />
      ) : (
        <>
          <table className="w-full table-fixed border-collapse">
            <caption className="sr-only">{periodLabel}</caption>
            <thead>
              <tr>
                {days.slice(0, 7).map((d) => (
                  <th key={d.getDay()} scope="col" className="pb-1 text-sm text-muted">
                    {new Intl.DateTimeFormat(loc, { weekday: "short" }).format(d)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: days.length / 7 }, (_, w) => (
                <tr key={w}>
                  {days.slice(w * 7, w * 7 + 7).map((d) => {
                    const items = byDay.get(dayKey(d)) ?? [];
                    const outside = d.getMonth() !== anchor.getMonth();
                    return (
                      <td
                        key={dayKey(d)}
                        className={`h-28 border border-line p-1 align-top ${outside ? "bg-sunken" : "bg-surface"}`}
                      >
                        <div
                          className={`tabular mb-1 grid h-7 w-7 place-items-center rounded-full text-sm font-semibold ${dayKey(d) === todayKey ? "bg-accent text-accent-ink" : outside ? "text-muted" : "text-ink"}`}
                        >
                          {d.getDate()}
                        </div>
                        <ul className="space-y-1">
                          {items.slice(0, 2).map((s) => (
                            <li key={s.id}>
                              <ShiftChip s={s} />
                            </li>
                          ))}
                          {items.length > 2 && (
                            <li className="text-xs text-muted">
                              {t("calendar.more", { count: items.length - 2 })}
                            </li>
                          )}
                        </ul>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          {byDay.size === 0 && (
            <div className="mt-4">
              <EmptyState
                title={t("calendar.empty")}
                action={
                  <Link to="/discover" className={buttonClass()}>
                    {t("calendar.findOpening")}
                  </Link>
                }
              />
            </div>
          )}
        </>
      )}
    </>
  );
}
