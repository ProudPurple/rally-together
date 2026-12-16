import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { ForecastRow, OrgEvent } from "../../api/types";
import { Icon, type IconName } from "../../components/Icon";
import { Button, Card, EmptyState, ErrorState, Loading, ProgressRing } from "../../components/ui";
import { buttonClass } from "../../components/buttonClass";
import { useAppState } from "../../hooks/useApp";
import { formatDate, formatShift } from "../../lib/format";
import { MatchDialog, RiskBadge } from "./Matching";

const pct = (x: number | null) => (x === null ? "-" : `${Math.round(x * 100)}%`);

/** Parse a plain "YYYY-MM-DD" as a local date (``new Date(iso)`` would read it as UTC). */
function localDay(isoDate: string): Date {
  const [y, m, d] = isoDate.split("-").map(Number);
  return new Date(y ?? 0, (m ?? 1) - 1, d ?? 1);
}

/** Month-and-day tile, the same one Home and the event pages use. */
function DateTile({ date }: { date: Date }) {
  return (
    <div
      aria-hidden="true"
      className="flex h-12 w-12 shrink-0 flex-col items-center justify-center rounded-md border border-line bg-surface text-ink"
    >
      <span className="text-[11px] font-semibold text-muted uppercase">
        {date.toLocaleDateString(undefined, { month: "short" })}
      </span>
      <span className="font-display text-xl leading-none font-semibold">{date.getDate()}</span>
    </div>
  );
}

/** A thin fill bar; the words next to it carry the numbers for screen readers. */
function FillBar({ filled, capacity }: { filled: number; capacity: number | null }) {
  const share = capacity ? Math.min(1, filled / capacity) : 0;
  return (
    <div aria-hidden="true" className="h-1.5 w-full overflow-hidden rounded-full bg-line">
      <div className="h-full rounded-full bg-bright" style={{ width: `${share * 100}%` }} />
    </div>
  );
}

/** One metric: icon chip, label and a large number. */
function StatTile({
  icon,
  label,
  value,
  rise,
}: {
  icon: IconName;
  label: string;
  value: string;
  rise: number;
}) {
  return (
    <Card as="li" rise={rise} className="flex flex-col gap-3">
      <span
        aria-hidden="true"
        className="grid h-9 w-9 place-items-center rounded-full bg-accent-soft text-accent"
      >
        <Icon name={icon} className="h-[18px] w-[18px]" />
      </span>
      <div>
        <p className="text-sm font-semibold text-muted">{label}</p>
        <p className="font-display text-3xl leading-tight font-semibold tracking-tight">{value}</p>
      </div>
    </Card>
  );
}

/** An at-risk shift as a tinted tile with its fill, badge and the two actions. */
function RiskTile({ shift, onMatch }: { shift: ForecastRow; onMatch: () => void }) {
  const { t } = useTranslation();
  return (
    <li className="flex flex-col gap-3 rounded-lg bg-sunken p-4">
      <div className="flex gap-3">
        <DateTile date={new Date(shift.starts_at)} />
        <div className="min-w-0">
          <p className="font-semibold text-ink">{shift.title}</p>
          <p className="text-sm text-muted">
            {shift.org_name}, {formatShift(shift.starts_at, shift.starts_at).split(" - ")[0]}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <RiskBadge forecast={shift} />
        <span className="text-sm text-muted">
          {t("org.riskRow", { filled: shift.filled, capacity: shift.capacity ?? "-" })}
        </span>
      </div>
      <FillBar filled={shift.filled} capacity={shift.capacity} />
      <div className="mt-auto flex flex-wrap items-center gap-3">
        <Button size="sm" onClick={onMatch}>
          {t("match.open")}
        </Button>
        {shift.event_id && (
          <Link
            to={`/org/events/${shift.event_id}`}
            className="text-sm font-semibold text-accent hover:underline"
          >
            {t("org.openEvent")}
          </Link>
        )}
      </div>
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
      <DateTile date={localDay(event.starts_on)} />
      <div className="min-w-0 flex-1">
        <h3 className="font-semibold">
          <Link to={`/org/events/${event.id}`} className="text-ink hover:underline">
            {event.title}
          </Link>
        </h3>
        <p className="text-sm text-muted">{dates}</p>
        <p className="mb-1.5 text-sm text-muted">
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
  const tiles: [IconName, string, string][] = [
    ["calendar", t("org.upcoming"), String(data.upcoming_shifts)],
    ["users", t("org.openSpots"), String(data.open_spots)],
    ["alert", t("org.atRisk"), String(data.at_risk_count)],
    ["clock", t("org.noShowRate"), pct(data.no_show_rate)],
  ];

  return (
    <>
      <header className="mt-2 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl text-ink md:text-4xl">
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
        className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-[1.6fr_1fr_1fr_1fr_1fr] [&>*]:min-w-0"
      >
        <Card as="li" rise={0} className="col-span-2 lg:col-span-1">
          <p className="text-sm font-semibold text-muted">{t("org.fillRate")}</p>
          <div className="mt-2">
            {data.fill_rate === null ? (
              <p className="text-muted">{t("org.noFillYet")}</p>
            ) : (
              <ProgressRing
                size={76}
                value={Math.round(data.fill_rate * 100)}
                max={100}
                label={t("org.fillRing", { pct: pct(data.fill_rate) })}
              />
            )}
          </div>
        </Card>
        {tiles.map(([icon, label, value], i) => (
          <StatTile key={label} icon={icon} label={label} value={value} rise={i + 1} />
        ))}
      </ul>

      <div className="mt-4 grid gap-4 lg:grid-cols-[2fr_1fr] [&>*]:min-w-0">
        <Card aria-labelledby="risk-h" rise={5}>
          <h2 id="risk-h" className="text-xl">
            {t("org.riskTitle")}
          </h2>
          <p className="mt-1 mb-4 max-w-[70ch] text-sm text-muted">{t("org.riskHelp")}</p>
          {data.at_risk.length === 0 ? (
            <EmptyState title={t("org.riskNone")} />
          ) : (
            <ul className="grid gap-3 md:grid-cols-2 [&>*]:min-w-0">
              {data.at_risk.map((s) => (
                <RiskTile
                  key={s.shift_id}
                  shift={s}
                  onMatch={() => setMatching({ id: s.shift_id, title: s.title })}
                />
              ))}
            </ul>
          )}
        </Card>

        <Card aria-labelledby="events-h" rise={6}>
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="events-h" className="text-xl">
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
