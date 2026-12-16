import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/client";
import type { EventShift, ShiftSignupRow } from "../../api/types";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  PageHeader,
} from "../../components/ui";
import { SpotsBadge } from "../../components/badges";
import { useErrorToast } from "../../hooks/useApp";
import { useToast } from "../../hooks/useToast";
import { formatDate, formatShift } from "../../lib/format";
import { AddSourceDialog } from "../Sources";
import { DuplicateDialog, EventDialog, ShiftDialog } from "./EventForms";
import { MatchDialog, RiskBadge } from "./Matching";

/** Events list with fill, plus New event and Import existing sheet. */
export function OrgEvents() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);
  const [importing, setImporting] = useState(false);
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["events"],
    queryFn: () => api.list_events(),
  });
  return (
    <>
      <PageHeader
        title={t("org.eventsTitle")}
        actions={
          <>
            <Button variant="secondary" onClick={() => setImporting(true)}>
              {t("org.importSheet")}
            </Button>
            <Button onClick={() => setCreating(true)}>{t("org.newEvent")}</Button>
          </>
        }
      />
      {isLoading ? (
        <Loading />
      ) : error || !data ? (
        <ErrorState error={error} onRetry={() => void refetch()} />
      ) : data.length === 0 ? (
        <EmptyState
          title={t("org.noEvents")}
          action={<Button onClick={() => setCreating(true)}>{t("org.newEvent")}</Button>}
        />
      ) : (
        <Card>
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-line text-xs font-semibold tracking-wide text-muted uppercase">
                <th scope="col" className="py-2">
                  {t("org.event")}
                </th>
                <th scope="col">{t("org.dates")}</th>
                <th scope="col">{t("org.filled")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.map((e) => (
                <tr key={e.id}>
                  <td className="py-3">
                    <Link
                      to={`/org/events/${e.id}`}
                      className="font-semibold text-ink hover:underline"
                    >
                      {e.title}
                    </Link>
                    <span className="block text-sm text-muted">{e.org_name}</span>
                  </td>
                  <td>
                    {formatDate(e.starts_on)} - {formatDate(e.ends_on)}
                  </td>
                  <td>{t("common.of", { a: e.filled, b: e.capacity })}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      <EventDialog
        open={creating}
        onOpenChange={setCreating}
        onSaved={(e) => navigate(`/org/events/${e.id}`)}
      />
      <AddSourceDialog open={importing} onOpenChange={setImporting} importAsEvent />
    </>
  );
}

function AttendanceButtons({ row, started }: { row: ShiftSignupRow; started: boolean }) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const toast = useToast();
  const errorToast = useErrorToast();
  const mark = useMutation({
    mutationFn: (status: "attended" | "no_show") => api.mark_attendance(row.id, status),
    onSuccess: () => {
      toast({ tone: "ok", title: t("org.attendanceSaved") });
      ["event", "roster", "person", "orgDashboard"].forEach(
        (k) => void qc.invalidateQueries({ queryKey: [k] }),
      );
    },
    onError: errorToast,
  });
  if (!started || row.status === "cancelled") return null;
  return (
    <div className="flex gap-1.5" role="group" aria-label={row.display_name}>
      <Button
        size="sm"
        variant={row.status === "attended" ? "primary" : "secondary"}
        aria-pressed={row.status === "attended"}
        disabled={mark.isPending}
        onClick={() => mark.mutate("attended")}
      >
        {t("org.attended")}
      </Button>
      <Button
        size="sm"
        variant={row.status === "no_show" ? "danger" : "secondary"}
        aria-pressed={row.status === "no_show"}
        disabled={mark.isPending}
        onClick={() => mark.mutate("no_show")}
      >
        {t("org.noShow")}
      </Button>
    </div>
  );
}

function ShiftCard({ shift, onEdit, now }: { shift: EventShift; onEdit: () => void; now: number }) {
  const { t } = useTranslation();
  const [matching, setMatching] = useState(false);
  const started = new Date(shift.starts_at).getTime() <= now;
  return (
    <Card as="li">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-semibold">{shift.role}</h2>
          <p className="text-sm text-muted">
            {formatShift(shift.starts_at, shift.ends_at)}
            {shift.min_age !== null && `, ${t("discover.minAge", { age: shift.min_age })}`}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <SpotsBadge open={shift.open_spots} />
            <span className="text-sm text-muted">
              {t("common.of", { a: shift.filled ?? 0, b: shift.capacity ?? "-" })}
            </span>
            {shift.source_label && (
              <Badge tone="accent">{t("org.fromSource", { label: shift.source_label })}</Badge>
            )}
            <RiskBadge forecast={shift.forecast} />
          </div>
        </div>
        <div className="flex flex-wrap items-start justify-end gap-2">
          {!started && (
            <Button size="sm" variant="secondary" onClick={() => setMatching(true)}>
              {t("match.open")}
            </Button>
          )}
          {shift.editable ? (
            <Button size="sm" variant="secondary" onClick={onEdit}>
              {t("org.editShift")}
            </Button>
          ) : (
            <p className="max-w-48 text-sm text-muted">{t("org.readOnly")}</p>
          )}
        </div>
      </div>
      {matching && (
        <MatchDialog shiftId={shift.id} title={shift.role} open onOpenChange={setMatching} />
      )}
      <h3 className="mt-4 mb-2 text-xs font-semibold tracking-wide text-muted uppercase">
        {t("org.people")}
      </h3>
      {shift.signups.length === 0 ? (
        <p className="text-sm text-muted">{t("org.noSignups")}</p>
      ) : (
        <ul className="divide-y divide-line">
          {shift.signups.map((row) => (
            <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <div className="flex items-center gap-2">
                <Link
                  to={`/org/roster/${row.user_id}`}
                  className="font-medium text-ink hover:underline"
                >
                  {row.display_name}
                </Link>
                <Badge
                  tone={
                    row.status === "attended"
                      ? "ok"
                      : row.status === "no_show"
                        ? "danger"
                        : "neutral"
                  }
                >
                  {t(`status.${row.status}`)}
                </Badge>
              </div>
              <AttendanceButtons row={row} started={started} />
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

/** One event: details, shifts with who is coming, attendance, and the shift editor. */
export function OrgEventPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const id = Number(useParams().id);
  const [editing, setEditing] = useState(false);
  const [duplicating, setDuplicating] = useState(false);
  const [shiftOpen, setShiftOpen] = useState(false);
  const [shift, setShift] = useState<EventShift | undefined>();
  // Read the clock once per visit; attendance buttons appear for shifts that have started.
  const [now] = useState(() => Date.now());
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["event", id],
    queryFn: () => api.get_event(id),
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorState error={error} onRetry={() => void refetch()} />;
  const openShift = (s?: EventShift) => {
    setShift(s);
    setShiftOpen(true);
  };
  return (
    <>
      <PageHeader
        title={data.title}
        crumbs={[{ label: t("org.eventsTitle"), to: "/org/events" }, { label: data.title }]}
        actions={
          <>
            <Button variant="secondary" onClick={() => setEditing(true)}>
              {t("org.editEvent")}
            </Button>
            <Button variant="secondary" onClick={() => setDuplicating(true)}>
              {t("org.duplicate")}
            </Button>
            <Button onClick={() => openShift()}>{t("org.addShift")}</Button>
          </>
        }
      />
      <p className="-mt-4 mb-6 text-muted">
        {data.org_name}, {formatDate(data.starts_on)} - {formatDate(data.ends_on)}
        {data.location_text && `, ${data.location_text}`}
      </p>
      {data.shifts.length === 0 ? (
        <EmptyState
          title={t("org.noShifts")}
          action={<Button onClick={() => openShift()}>{t("org.addShift")}</Button>}
        />
      ) : (
        <ul className="space-y-4">
          {data.shifts.map((s) => (
            <ShiftCard key={s.id} shift={s} now={now} onEdit={() => openShift(s)} />
          ))}
        </ul>
      )}
      <EventDialog open={editing} onOpenChange={setEditing} event={data} />
      <ShiftDialog open={shiftOpen} onOpenChange={setShiftOpen} eventId={data.id} shift={shift} />
      <DuplicateDialog
        open={duplicating}
        onOpenChange={setDuplicating}
        eventId={data.id}
        onDone={(e) => navigate(`/org/events/${e.id}`)}
      />
    </>
  );
}
