import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { AlertItem, ShiftView } from "../api/types";
import { Icon } from "../components/Icon";
import { OpportunityRow } from "../components/OpportunityCardView";
import { Card, EmptyState, ErrorState, Loading, ProgressRing } from "../components/ui";
import { buttonClass } from "../components/buttonClass";
import { formatRelative, formatShift } from "../lib/format";

/** Small grey label at the top of a tile; the tile's region is named by it. */
function TileLabel({ id, children }: { id: string; children: string }) {
  return (
    <h2 id={id} className="text-sm font-semibold text-muted">
      {children}
    </h2>
  );
}

/** The soonest shift, shown large on a cobalt tint, with any conflict spelled out. */
function NextShift({ shift }: { shift: ShiftView }) {
  const { t } = useTranslation();
  return (
    <div className="rounded-lg bg-accent-soft p-5">
      <p className="text-sm text-muted">{formatShift(shift.starts_at, shift.ends_at)}</p>
      <p className="mt-1 font-display text-2xl leading-tight font-semibold">
        <Link to={`/opportunity/${shift.opportunity_id}`} className="text-ink hover:underline">
          {shift.title}
        </Link>
      </p>
      <p className="mt-1 text-sm text-muted">
        {[shift.org_name, shift.location_text].filter(Boolean).join(", ")}
      </p>
      {shift.conflicts.length > 0 && (
        <p className="mt-2 flex items-center gap-1 text-sm font-medium text-danger">
          <Icon name="alert" /> {t("calendar.conflictWith", { title: shift.conflicts[0]?.title })}
        </p>
      )}
    </div>
  );
}

/** One slot alert with a bell chip, its place and how long ago it arrived. */
function AlertRow({ alert }: { alert: AlertItem }) {
  const { t } = useTranslation();
  const title = t("events.slotOpened", { title: alert.payload.title });
  return (
    <li className="flex gap-3">
      <span
        aria-hidden="true"
        className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-accent-soft text-accent"
      >
        <Icon name="bell" className="h-[18px] w-[18px]" />
      </span>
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

/** Volunteer home: a greeting row, then a grid of next shifts, goal, hours and alerts. */
export default function Home() {
  const { t } = useTranslation();
  const { data, error, refetch, isLoading } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.get_dashboard(),
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorState error={error} onRetry={() => void refetch()} />;
  const goal = data.goal_hours ?? data.goals[0]?.target_hours ?? null;
  const [first, ...rest] = data.next_shifts;
  return (
    <>
      <header className="mt-2 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl text-ink md:text-4xl">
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

      <div className="mt-6 grid gap-4 md:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr] [&>*]:min-w-0">
        <Card
          className="flex flex-col gap-4 md:col-span-2 lg:col-span-1 lg:row-span-2"
          aria-labelledby="next-h"
          rise={0}
        >
          <TileLabel id="next-h">{t("home.nextShifts")}</TileLabel>
          {first ? (
            <>
              <NextShift shift={first} />
              {rest.length > 0 && (
                <ul className="divide-y divide-line">
                  {rest.slice(0, 3).map((s) => (
                    <li
                      key={s.id}
                      className="flex flex-wrap justify-between gap-x-4 gap-y-1 py-2.5"
                    >
                      <div className="min-w-0">
                        <Link
                          to={`/opportunity/${s.opportunity_id}`}
                          className="font-semibold text-ink hover:underline"
                        >
                          {s.title}
                        </Link>
                        <p className="text-sm text-muted">{s.org_name}</p>
                      </div>
                      <p className="text-sm text-muted">
                        {formatShift(s.starts_at, s.ends_at).split(" - ")[0]}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </>
          ) : (
            <EmptyState
              title={t("home.noShifts")}
              action={
                <Link className={buttonClass("primary", "sm")} to="/discover">
                  {t("home.findShifts")}
                </Link>
              }
            />
          )}
        </Card>

        <Card aria-labelledby="goal-h" rise={1}>
          <TileLabel id="goal-h">{t("home.progress")}</TileLabel>
          <div className="mt-3">
            {goal ? (
              <ProgressRing
                size={84}
                value={data.hours.verified}
                max={goal}
                label={t("home.verifiedOf", { verified: data.hours.verified, goal })}
              />
            ) : (
              <Link to="/hours" className="font-semibold text-accent underline">
                {t("home.noGoal")}
              </Link>
            )}
          </div>
        </Card>

        <Card aria-labelledby="verified-h" rise={2}>
          <TileLabel id="verified-h">{t("home.verifiedTitle")}</TileLabel>
          <p className="mt-2 font-display text-4xl font-semibold tracking-tight">
            {data.hours.verified}
          </p>
          <p className="text-sm text-muted">{t("home.selfCount", { count: data.hours.self })}</p>
        </Card>

        <Card className="md:col-span-2" aria-labelledby="alerts-h" rise={3}>
          <TileLabel id="alerts-h">{t("home.alerts")}</TileLabel>
          {data.alerts.length === 0 ? (
            <p className="mt-2 text-muted">{t("home.noAlerts")}</p>
          ) : (
            <ul className={`mt-3 grid gap-3 ${data.alerts.length > 1 ? "lg:grid-cols-2" : ""}`}>
              {data.alerts.slice(0, 2).map((a) => (
                <AlertRow key={a.id} alert={a} />
              ))}
            </ul>
          )}
        </Card>
      </div>

      <section className="mt-10" aria-labelledby="sugg-h">
        <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="sugg-h" className="text-2xl">
            {t("home.suggestions")}
          </h2>
          <Link to="/discover" className="font-semibold text-accent hover:underline">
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
          <ul className="grid gap-3 lg:grid-cols-2 [&>*]:min-w-0">
            {data.suggestions.map((c) => (
              <OpportunityRow key={c.id} card={c} />
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
