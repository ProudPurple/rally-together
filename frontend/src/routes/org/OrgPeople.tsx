import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import type { HoursEntry, PersonSignup } from "../../api/types";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  PageHeader,
  TextField,
} from "../../components/ui";
import { useErrorToast } from "../../hooks/useApp";
import { useToast } from "../../hooks/useToast";
import { formatDate, formatShift } from "../../lib/format";

/** Roster with hours and reliability (shown with its count so small numbers aren't misleading). */
export function OrgRoster() {
  const { t } = useTranslation();
  const [text, setText] = useState("");
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["roster", text],
    queryFn: () => api.list_roster({ text }),
  });
  return (
    <>
      <PageHeader title={t("org.rosterTitle")} />
      <div className="mb-4 max-w-sm">
        <TextField
          label={t("org.rosterSearch")}
          type="search"
          data-search
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      </div>
      {isLoading ? (
        <Loading />
      ) : error || !data ? (
        <ErrorState error={error} onRetry={() => void refetch()} />
      ) : data.length === 0 ? (
        <EmptyState title={t("org.noPeople")} />
      ) : (
        <Card>
          <div className="relative overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-line text-xs font-semibold tracking-wide text-muted uppercase">
                  <th scope="col" className="py-2">
                    {t("org.name")}
                  </th>
                  <th scope="col">{t("hours.total")}</th>
                  <th scope="col">{t("org.signups")}</th>
                  <th scope="col">{t("org.reliability")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.map((p) => (
                  <tr key={p.id}>
                    <td className="py-3">
                      <Link
                        to={`/org/roster/${p.id}`}
                        className="font-semibold text-ink hover:underline"
                      >
                        {p.display_name}
                      </Link>
                      <span className="block text-sm text-muted">{p.email}</span>
                    </td>
                    <td>{p.hours}</td>
                    <td>{p.signups}</td>
                    <td>
                      {p.reliability.score === null
                        ? t("org.noHistory")
                        : t("org.reliabilityValue", {
                            pct: Math.round(p.reliability.score * 100),
                            n: p.reliability.counted,
                          })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </>
  );
}

function useInvalidatePerson() {
  const qc = useQueryClient();
  return () =>
    ["person", "roster", "event", "orgDashboard"].forEach(
      (k) => void qc.invalidateQueries({ queryKey: [k] }),
    );
}

function SignupRow({ su, now }: { su: PersonSignup; now: number }) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorToast = useErrorToast();
  const refresh = useInvalidatePerson();
  const mark = useMutation({
    mutationFn: (status: "attended" | "no_show") => api.mark_attendance(su.id, status),
    onSuccess: () => {
      toast({ tone: "ok", title: t("org.attendanceSaved") });
      refresh();
    },
    onError: errorToast,
  });
  const started = new Date(su.starts_at).getTime() <= now;
  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-2.5">
      <div>
        <p className="font-medium">{su.title}</p>
        <p className="text-sm text-muted">
          {su.org_name}, {formatShift(su.starts_at, su.ends_at)}
        </p>
      </div>
      <div className="flex items-center gap-2">
        <Badge
          tone={su.status === "attended" ? "ok" : su.status === "no_show" ? "danger" : "neutral"}
        >
          {t(`status.${su.status}`)}
        </Badge>
        {started && su.status !== "cancelled" && (
          <div className="flex gap-1.5" role="group" aria-label={su.title}>
            <Button
              size="sm"
              variant={su.status === "attended" ? "primary" : "secondary"}
              aria-pressed={su.status === "attended"}
              disabled={mark.isPending}
              onClick={() => mark.mutate("attended")}
            >
              {t("org.attended")}
            </Button>
            <Button
              size="sm"
              variant={su.status === "no_show" ? "danger" : "secondary"}
              aria-pressed={su.status === "no_show"}
              disabled={mark.isPending}
              onClick={() => mark.mutate("no_show")}
            >
              {t("org.noShow")}
            </Button>
          </div>
        )}
      </div>
    </li>
  );
}

function HoursRow({ entry }: { entry: HoursEntry }) {
  const { t } = useTranslation();
  const toast = useToast();
  const errorToast = useErrorToast();
  const refresh = useInvalidatePerson();
  const verify = useMutation({
    mutationFn: () => api.verify_hours(entry.id),
    onSuccess: () => {
      toast({ tone: "ok", title: t("org.verified") });
      refresh();
    },
    onError: errorToast,
  });
  const how =
    entry.verification_method === "self"
      ? t("org.method_self")
      : t("org.verifiedHow", {
          method: t(`org.method_${entry.verification_method}`),
          name: entry.verified_by ?? "",
        });
  return (
    <tr>
      <td className="py-2.5">{formatDate(entry.date)}</td>
      <td>{entry.org_name}</td>
      <td className="text-right font-semibold">{entry.hours}</td>
      <td className="pl-4">
        <Badge
          tone={entry.verification_method === "self" ? "neutral" : "ok"}
          icon={entry.verification_method === "self" ? "pencil" : "check"}
        >
          {how}
        </Badge>
      </td>
      <td className="text-right">
        {entry.verification_method === "self" && entry.hours > 0 && (
          <Button
            size="sm"
            variant="secondary"
            disabled={verify.isPending}
            onClick={() => verify.mutate()}
          >
            {t("org.verify")}
          </Button>
        )}
      </td>
    </tr>
  );
}

/** One roster person: reliability, shifts with attendance, and hours with who verified them. */
export function OrgPersonPage() {
  const { t } = useTranslation();
  const id = Number(useParams().id);
  const [now] = useState(() => Date.now());
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["person", id],
    queryFn: () => api.get_person(id),
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorState error={error} onRetry={() => void refetch()} />;
  const hours = data.hours.filter((h) => h.hours > 0);
  return (
    <>
      <PageHeader
        title={data.display_name}
        crumbs={[{ label: t("org.rosterTitle"), to: "/org/roster" }, { label: data.display_name }]}
      />
      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <Card as="div" className="flex flex-col justify-between gap-2">
          <p className="text-sm text-muted">{t("hours.total")}</p>
          <p className="text-3xl font-bold">{data.total_hours}</p>
        </Card>
        <Card as="div" className="flex flex-col justify-between gap-2">
          <p className="text-sm text-muted">{t("org.reliability")}</p>
          <p className="text-3xl font-bold">
            {data.reliability.score === null ? "-" : `${Math.round(data.reliability.score * 100)}%`}
          </p>
          <p className="text-sm text-muted">
            {t("common.of", { a: data.reliability.attended, b: data.reliability.counted })}
          </p>
        </Card>
        <Card as="div" className="flex flex-col justify-between gap-2">
          <p className="text-sm text-muted">{t("org.signups")}</p>
          <p className="text-3xl font-bold">{data.signups.length}</p>
        </Card>
      </div>
      <div className="grid [&>*]:min-w-0 gap-6 xl:grid-cols-2">
        <Card aria-labelledby="ps-h">
          <h2 id="ps-h" className="mb-2 text-2xl">
            {t("org.personSignups")}
          </h2>
          {data.signups.length === 0 ? (
            <p className="text-muted">{t("org.noSignups")}</p>
          ) : (
            <ul className="divide-y divide-line">
              {data.signups.map((su) => (
                <SignupRow key={su.id} su={su} now={now} />
              ))}
            </ul>
          )}
        </Card>
        <Card aria-labelledby="ph-h">
          <h2 id="ph-h" className="mb-2 text-2xl">
            {t("org.personHours")}
          </h2>
          {hours.length === 0 ? (
            <p className="text-muted">{t("org.noPersonHours")}</p>
          ) : (
            <div className="relative overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs font-semibold tracking-wide text-muted uppercase">
                    <th scope="col" className="py-2">
                      {t("hours.table.date")}
                    </th>
                    <th scope="col">{t("hours.table.org")}</th>
                    <th scope="col" className="text-right">
                      {t("hours.table.hours")}
                    </th>
                    <th scope="col" className="pl-4">
                      {t("hours.table.verification")}
                    </th>
                    <th scope="col">
                      <span className="sr-only">{t("org.verify")}</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {hours.map((h) => (
                    <HoursRow key={h.id} entry={h} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
