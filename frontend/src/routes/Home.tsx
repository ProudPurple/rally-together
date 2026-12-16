import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { AlertItem, ShiftView } from "../api/types";
import { SourceBadge, SourceDot } from "../components/badges";
import { buttonClass } from "../components/buttonClass";
import { DateBlock } from "../components/DateBlock";
import { Icon } from "../components/Icon";
import { OpportunityRow } from "../components/OpportunityCardView";
import { Card, EmptyState, ErrorState, Loading, StatCard } from "../components/ui";
import { formatRelative, formatTime } from "../lib/format";

/** One upcoming shift: date block, title, organization and time, and the site it came from. */
function ShiftRow({ shift }: { shift: ShiftView }) {
  const { t } = useTranslation();
  const clash = shift.conflicts[0];
  return (
    <li className="flex items-center gap-4 py-3">
      <DateBlock iso={shift.starts_at} />
      <div className="min-w-0 flex-1">
        <Link
          to={`/opportunity/${shift.opportunity_id}`}
          className="font-semibold text-ink hover:underline"
        >
          {shift.title}
        </Link>
        <p className="text-sm text-muted">
          {shift.org_name}, {formatTime(shift.starts_at)} - {formatTime(shift.ends_at)}
        </p>
        {clash && (
          <p className="mt-0.5 flex items-center gap-1 text-sm font-medium text-danger">
            <Icon name="alert" /> {t("calendar.conflictWith", { title: clash.title })}
          </p>
        )}
      </div>
      <SourceBadge type={shift.source_type} />
    </li>
  );
}

/** One slot alert with a bell, its place and how long ago it arrived. */
function AlertRow({ alert }: { alert: AlertItem }) {
  const { t } = useTranslation();
  const title = t("events.slotOpened", { title: alert.payload.title });
  return (
    <li className="flex gap-3 py-3">
      <Icon name="bell" className="mt-0.5 h-5 w-5 text-accent" />
      <div className="min-w-0">
        <p className="font-semibold">
          {alert.payload.opportunity_id ? (
            <Link to={`/opportunity/${alert.payload.opportunity_id}`} className="hover:underline">
              {title}
            </Link>
          ) : (
            title
          )}
        </p>
        <p className="text-sm text-muted">
          {[alert.payload.org_name, formatRelative(alert.created_at)].filter(Boolean).join(", ")}
        </p>
      </div>
    </li>
  );
}

/** Volunteer home: greeting, four key numbers, next shifts by source, alerts and suggestions. */
export default function Home() {
  const { t } = useTranslation();
  const { data, error, refetch, isLoading } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.get_dashboard(),
  });
  const sources = useQuery({ queryKey: ["sources"], queryFn: () => api.list_sources() });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorState error={error} onRetry={() => void refetch()} />;
  const goal = data.goal_hours ?? data.goals[0]?.target_hours ?? null;
  const share = goal ? data.hours.verified / goal : 0;
  // The same opening can raise several alerts; show each opening once, newest first.
  const alerts = data.alerts.filter(
    (a, i, all) =>
      !a.payload.opportunity_id ||
      all.findIndex((b) => b.payload.opportunity_id === a.payload.opportunity_id) === i,
  );
  const sourceTypes = [...new Set((sources.data ?? []).map((src) => src.type))];
  return (
    <>
      <header className="mt-1 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[1.75rem] leading-tight text-ink">
            {t("home.greeting", { name: data.display_name })}
          </h1>
          <p className="mt-1 max-w-[60ch] text-muted">{t("home.heroSub")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/hours" className={buttonClass("secondary")}>
            {t("home.logHours")}
          </Link>
          <Link to="/discover" className={buttonClass("primary")}>
            {t("home.findShifts")}
          </Link>
        </div>
      </header>

      <ul
        aria-label={t("home.keyNumbers")}
        className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4 [&>*]:min-w-0"
      >
        <StatCard
          label={t("home.verifiedTitle")}
          value={String(data.hours.verified)}
          note={t("home.selfCount", { count: data.hours.self })}
        />
        {goal ? (
          <StatCard
            label={t("home.progress")}
            value={`${Math.round(Math.min(1, share) * 100)}%`}
            progress={share}
            note={t("home.verifiedOf", { verified: data.hours.verified, goal })}
          />
        ) : (
          <Card as="li" className="flex flex-col gap-1">
            <p className="text-sm font-semibold text-muted">{t("home.progress")}</p>
            <Link to="/hours" className="mt-2 font-semibold text-accent underline">
              {t("home.noGoal")}
            </Link>
          </Card>
        )}
        <StatCard label={t("home.upcomingCount")} value={String(data.next_shifts.length)} />
        <Card as="li" className="flex flex-col gap-1">
          <p className="text-sm font-semibold text-muted">{t("home.sourcesCount")}</p>
          <p className="tabular text-[2rem] leading-tight font-semibold tracking-tight text-ink">
            {sources.data ? sources.data.length : "-"}
          </p>
          <ul className="flex flex-wrap gap-x-3 gap-y-1">
            {sourceTypes.map((type) => (
              <li key={type} className="flex items-center gap-1.5 text-sm text-muted">
                <SourceDot type={type} />
                {t(`sourceTypes.${type}`, { defaultValue: type })}
              </li>
            ))}
          </ul>
        </Card>
      </ul>

      <div className="mt-4 grid gap-4 lg:grid-cols-[2fr_1fr] [&>*]:min-w-0">
        <Card aria-labelledby="next-h">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="next-h" className="text-lg">
              {t("home.nextShifts")}
            </h2>
            <Link to="/calendar" className="text-sm font-semibold text-accent hover:underline">
              {t("home.openCalendar")}
            </Link>
          </div>
          {data.next_shifts.length > 0 ? (
            <ul className="mt-1 divide-y divide-line">
              {data.next_shifts.slice(0, 5).map((s) => (
                <ShiftRow key={s.id} shift={s} />
              ))}
            </ul>
          ) : (
            <div className="mt-3">
              <EmptyState
                title={t("home.noShifts")}
                action={
                  <Link className={buttonClass("primary", "sm")} to="/discover">
                    {t("home.findShifts")}
                  </Link>
                }
              />
            </div>
          )}
        </Card>

        <Card aria-labelledby="alerts-h">
          <h2 id="alerts-h" className="text-lg">
            {t("home.alerts")}
          </h2>
          {alerts.length === 0 ? (
            <p className="mt-2 text-muted">{t("home.noAlerts")}</p>
          ) : (
            <ul className="mt-1 divide-y divide-line">
              {alerts.slice(0, 4).map((a) => (
                <AlertRow key={a.id} alert={a} />
              ))}
            </ul>
          )}
        </Card>
      </div>

      <section className="mt-10" aria-labelledby="sugg-h">
        <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="sugg-h" className="text-xl">
            {t("home.suggestions")}
          </h2>
          <Link to="/discover" className="text-sm font-semibold text-accent hover:underline">
            {t("home.seeAll")}
          </Link>
        </div>
        {data.suggestions.length === 0 ? (
          <EmptyState
            title={t("home.noSuggestions")}
            action={
              <Link to="/sources" className={buttonClass("primary", "sm")}>
                {t("sources.add")}
              </Link>
            }
          />
        ) : (
          <ul className="divide-y divide-line rounded-lg border border-line bg-surface shadow-card">
            {data.suggestions.map((c) => (
              <OpportunityRow key={c.id} card={c} />
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
