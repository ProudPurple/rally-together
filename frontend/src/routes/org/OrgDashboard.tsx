import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { ForecastRow, OrgEvent } from "../../api/types";
import { DateBlock } from "../../components/DateBlock";
import { Button, Card, EmptyState, ErrorState, Loading, StatCard } from "../../components/ui";
import { buttonClass } from "../../components/buttonClass";
import { useAppState } from "../../hooks/useApp";
import { formatDate, formatTime } from "../../lib/format";
import { MatchDialog, RiskBadge } from "./Matching";

const pct = (x: number | null) => (x === null ? "-" : `${Math.round(x * 100)}%`);

/** Parse a plain "YYYY-MM-DD" as a local date (``new Date(iso)`` would read it as UTC). */
function localDay(isoDate: string): Date {
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Date(y ?? 0, (m ?? 1) - 1, d ?? 1);
}

/** A thin fill bar; the words next to it carry the numbers for screen readers. */
function FillBar({ filled, capacity }: { filled: number; capacity: number | null }) {
  const share = capacity ? Math.min(1, filled / capacity) : 0;
  return (
    <div aria-hidden="true" className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-sunken">
      <div className="h-full rounded-full bg-accent" style={{ width: `${share * 100}%` }} />
    </div>
  );
}

/** An at-risk shift as one list row: date, title, fill, risk and the matching action. */
function RiskRow({ shift, onMatch }: { shift: ForecastRow; onMatch: () => void }) {
  const { t } = useTranslation();
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
      <DateBlock iso={shift.starts_at} />
      <div className="min-w-[12rem] flex-1">
        <p className="font-semibold text-ink">
          {shift.event_id ? (
            <Link to={`/org/events/${shift.event_id}`} className="hover:underline">
              {shift.title}
            </Link>
          ) : (
            shift.title
          )}
        </p>
        <p className="text-sm text-muted">
          {shift.org_name}, {formatTime(shift.starts_at)}
        </p>
      </div>
      <div className="w-36">
        <p className="tabular text-sm text-muted">
          {t("org.riskRow", { filled: shift.filled, capacity: shift.capacity ?? "-" })}
        </p>
        <FillBar filled={shift.filled} capacity={shift.capacity} />
      </div>
      <RiskBadge forecast={shift} />
      <Button size="sm" variant="secondary" onClick={onMatch}>
        {t("match.open")}
      </Button>
    </li>
  );
}

/** An upcoming event as a compact row with its dates and fill. */
function EventRow({ event }: { event: OrgEvent }) {
  const { t } = useTranslation();
  const dates =
    event.starts_on === event.ends_on
      ? formatDate(event.starts_on)
      : `${formatDate(event.starts_on)} - ${formatDate(event.ends_on)}`;
  return (
    <li className="flex gap-3 py-3">
      <DateBlock iso={localDay(event.starts_on).toISOString()} />
      <div className="min-w-0 flex-1">
        <h3 className="font-semibold">
          <Link to={`/org/events/${event.id}`} className="text-ink hover:underline">
            {event.title}
          </Link>
        </h3>
        <p className="text-sm text-muted">{dates}</p>
        <p className="tabular mb-1.5 text-sm text-muted">
          {t("org.shiftsSpots", {
            count: event.shift_count,
            filled: event.filled,
            capacity: event.capacity,
          })}
        </p>
        <FillBar filled={event.filled} capacity={event.capacity} />
      </div>
    </li>
  );
}

/** Organizer dashboard: greeting row, fill rate and metrics, then shifts at risk and events. */
export function OrgDashboard() {
  const { t } = useTranslation();
  const [matching, setMatching] = useState<{ id: number; title: string } | null>(null);
  const app = useAppState();
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["orgDashboard"],
    queryFn: () => api.get_org_dashboard(),
  });
  const events = useQuery({ queryKey: ["events"], queryFn: () => api.list_events() });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorState error={error} onRetry={() => void refetch()} />;

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const upcoming = (events.data ?? [])
    .filter((e) => localDay(e.ends_on) >= today)
    .sort((a, b) => a.starts_on.localeCompare(b.starts_on))
    .slice(0, 4);
  const name = app.data?.display_name;
  return (
    <>
      <header className="mt-1 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[1.75rem] leading-tight text-ink">
            {name ? t("home.greeting", { name }) : t("org.dashboardTitle")}
          </h1>
          <p className="mt-1 max-w-[60ch] text-muted">{t("org.heroSub")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/org/kiosk" className={buttonClass("secondary")}>
            {t("org.openKiosk")}
          </Link>
          <Link to="/org/events" className={buttonClass("primary")}>
            {t("org.manageEvents")}
          </Link>
        </div>
      </header>

      <ul
        aria-label={t("org.metrics")}
        className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-5 [&>*]:min-w-0"
      >
        <StatCard
          label={t("org.fillRate")}
          value={pct(data.fill_rate)}
          progress={data.fill_rate ?? 0}
          note={data.fill_rate === null ? t("org.noFillYet") : undefined}
        />
        <StatCard label={t("org.upcoming")} value={String(data.upcoming_shifts)} />
        <StatCard label={t("org.openSpots")} value={String(data.open_spots)} />
        <StatCard label={t("org.atRisk")} value={String(data.at_risk_count)} />
        <StatCard label={t("org.noShowRate")} value={pct(data.no_show_rate)} />
      </ul>

      <div className="mt-4 grid gap-4 lg:grid-cols-[2fr_1fr] [&>*]:min-w-0">
        <Card aria-labelledby="risk-h">
          <h2 id="risk-h" className="text-lg">
            {t("org.riskTitle")}
          </h2>
          <p className="mt-1 max-w-[70ch] text-sm text-muted">{t("org.riskHelp")}</p>
          {data.at_risk.length === 0 ? (
            <EmptyState title={t("org.riskNone")} />
          ) : (
            <ul className="mt-1 divide-y divide-line">
              {data.at_risk.map((s) => (
                <RiskRow
                  key={s.shift_id}
                  shift={s}
                  onMatch={() => setMatching({ id: s.shift_id, title: s.title })}
                />
              ))}
            </ul>
          )}
        </Card>

        <Card aria-labelledby="events-h">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="events-h" className="text-lg">
              {t("org.upcomingEvents")}
            </h2>
            <Link to="/org/events" className="text-sm font-semibold text-accent hover:underline">
              {t("org.seeAllEvents")}
            </Link>
          </div>
          {events.isLoading ? (
            <Loading />
          ) : upcoming.length === 0 ? (
            <div className="mt-3">
              <EmptyState
                title={t("org.noUpcoming")}
                action={
                  <Link to="/org/events" className={buttonClass("primary", "sm")}>
                    {t("org.newEvent")}
                  </Link>
                }
              />
            </div>
          ) : (
            <ul className="mt-1 divide-y divide-line">
              {upcoming.map((e) => (
                <EventRow key={e.id} event={e} />
              ))}
            </ul>
          )}
        </Card>
      </div>

      {matching && (
        <MatchDialog
          shiftId={matching.id}
          title={matching.title}
          open
          onOpenChange={(o) => !o && setMatching(null)}
        />
      )}
    </>
  );
}
