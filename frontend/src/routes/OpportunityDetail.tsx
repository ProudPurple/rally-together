import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { ShiftBrief, ShiftView } from "../api/types";
import { SourceBadge, SpotsBadge } from "../components/badges";
import { Dialog } from "../components/Dialog";
import { useToast } from "../hooks/useToast";
import { Badge, Button, Card, EmptyState, ErrorState, Loading, PageHeader } from "../components/ui";
import { useErrorToast } from "../hooks/useApp";
import { deliverFile } from "../lib/download";
import { formatShift } from "../lib/format";
import { Icon } from "../components/Icon";

/** Opportunity detail: shifts with open spots, conflict checks and signup recording. */
export default function OpportunityDetail() {
  const { t } = useTranslation();
  const { id } = useParams();
  const qc = useQueryClient();
  const toast = useToast();
  const errorToast = useErrorToast();
  const [conflict, setConflict] = useState<{ shift: ShiftView; with: ShiftBrief[] } | null>(null);
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["opportunity", Number(id)],
    queryFn: () => api.get_opportunity(Number(id)),
  });

  const refresh = () =>
    ["opportunity", "dashboard", "signups", "feed"].forEach(
      (k) => void qc.invalidateQueries({ queryKey: [k] }),
    );
  const signUp = useMutation({
    mutationFn: ({ shift, confirm }: { shift: ShiftView; confirm: boolean }) =>
      api.record_signup(shift.id, confirm),
    onSuccess: () => {
      setConflict(null);
      toast({ tone: "ok", title: t("detail.signedUpToast"), body: t("detail.recordNote") });
      refresh();
    },
    onError: (err, { shift }) => {
      if (err instanceof ApiError && err.code === "SHIFT_CONFLICT")
        setConflict({ shift, with: err.details?.conflicts ?? [] });
      else errorToast(err);
    },
  });
  const cancel = useMutation({
    mutationFn: (signupId: number) => api.cancel_signup(signupId),
    onSuccess: () => {
      toast({ tone: "info", title: t("detail.cancelledToast") });
      refresh();
    },
    onError: errorToast,
  });
  const addToCalendar = async (shift: ShiftView) => {
    try {
      const result = await api.export_calendar(null, [shift.id]);
      if (result.content !== null) {
        deliverFile(result, `rally-shift-${shift.id}.ics`);
        toast({ tone: "ok", title: t("detail.downloaded") });
      } else if (result.path)
        toast({ tone: "ok", title: t("detail.savedTo", { path: result.path }) });
    } catch (err) {
      errorToast(err);
    }
  };

  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorState error={error} onRetry={() => void refetch()} />;
  const sourceUrl = data.shifts.find((s) => s.source_url)?.source_url;

  return (
    <>
      <PageHeader
        title={data.title}
        crumbs={[{ label: t("nav.discover"), to: "/discover" }, { label: data.title }]}
        actions={
          sourceUrl ? (
            <Button
              variant="secondary"
              onClick={() => void api.open_external(sourceUrl).catch(errorToast)}
            >
              {t("detail.openSource")} <Icon name="external" />
            </Button>
          ) : undefined
        }
      />
      <div className="grid gap-6 lg:grid-cols-[1fr_18rem]">
        <Card aria-labelledby="shifts-h">
          <h2 id="shifts-h" className="mb-3 text-2xl">
            {t("detail.shifts")}
          </h2>
          {data.shifts.length === 0 ? (
            <EmptyState title={t("detail.noShifts")} />
          ) : (
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-line text-xs font-semibold tracking-wide text-muted uppercase">
                  <th scope="col" className="py-2">
                    {t("detail.when")}
                  </th>
                  <th scope="col">{t("detail.spots")}</th>
                  <th scope="col">{t("detail.status")}</th>
                  <th scope="col">
                    <span className="sr-only">{t("detail.actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.shifts.map((s) => (
                  <tr key={s.id} className="align-top">
                    <td className="py-3 pr-2">
                      {formatShift(s.starts_at, s.ends_at)}
                      {s.also_on.length > 0 && (
                        <span className="block text-sm text-muted">
                          {t("opportunity.alsoOn", { sites: s.also_on.join(", ") })}
                        </span>
                      )}
                    </td>
                    <td className="py-3 pr-2">
                      <SpotsBadge open={s.open_spots} />
                    </td>
                    <td className="py-3 pr-2 text-sm">
                      {s.my_signup_id ? (
                        <Badge tone="ok" icon="check">
                          {t("detail.signedUp")}
                        </Badge>
                      ) : !s.eligible ? (
                        <Badge tone="warn">{t("detail.tooYoung", { age: s.min_age })}</Badge>
                      ) : s.conflicts.length ? (
                        <span className="font-medium text-danger">
                          <Icon name="alert" className="mr-1 inline h-4 w-4" />
                          {t("detail.conflict", { title: s.conflicts[0]?.title })}
                        </span>
                      ) : (
                        <span className="text-muted">{t("detail.noConflict")}</span>
                      )}
                    </td>
                    <td className="py-3">
                      <div className="flex flex-wrap justify-end gap-2">
                        {s.my_signup_id ? (
                          <>
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => void addToCalendar(s)}
                            >
                              {t("detail.addCalendar")}
                            </Button>
                            <Button
                              size="sm"
                              variant="danger"
                              onClick={() => s.my_signup_id && cancel.mutate(s.my_signup_id)}
                            >
                              {t("detail.cancelSignup")}
                            </Button>
                          </>
                        ) : (
                          <Button
                            size="sm"
                            disabled={!s.eligible || signUp.isPending}
                            onClick={() => signUp.mutate({ shift: s, confirm: false })}
                          >
                            {t("detail.signUp")}
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="mt-3 text-sm text-muted">{t("detail.recordNote")}</p>
        </Card>
        <Card aria-labelledby="about-h">
          <h2 id="about-h" className="mb-2 text-xl">
            {t("detail.about")}
          </h2>
          <p className="mb-3">{data.description}</p>
          <dl className="space-y-2 text-sm">
            <div>
              <dt className="text-muted">{t("discover.organizations")}</dt>
              <dd>{data.org_name}</dd>
            </div>
            {data.location_text && (
              <div>
                <dt className="text-muted">{t("detail.location")}</dt>
                <dd>{data.location_text}</dd>
              </div>
            )}
            <div>
              <dt className="text-muted">{t("detail.source")}</dt>
              <dd>
                <SourceBadge type={data.source_type} />{" "}
                <span className="ml-1">{data.source_label}</span>
              </dd>
            </div>
          </dl>
        </Card>
      </div>
      <Dialog
        open={conflict !== null}
        onOpenChange={(o) => !o && setConflict(null)}
        title={t("detail.conflictTitle")}
        description={t("detail.conflictBody")}
      >
        <ul className="mb-4 space-y-1">
          {conflict?.with.map((c) => (
            <li key={c.id}>
              <strong>{c.title}</strong> - {formatShift(c.starts_at, c.ends_at)}
            </li>
          ))}
        </ul>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConflict(null)}>
            {t("common.cancel")}
          </Button>
          <Button
            onClick={() => conflict && signUp.mutate({ shift: conflict.shift, confirm: true })}
          >
            {t("detail.conflictConfirm")}
          </Button>
        </div>
      </Dialog>
    </>
  );
}
