import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { ForecastRow, MatchReason } from "../../api/types";
import { Dialog } from "../../components/Dialog";
import { Badge, Button, ErrorState, Loading } from "../../components/ui";
import { useErrorToast } from "../../hooks/useApp";
import { useToast } from "../../hooks/useToast";

const pct = (x: number) => `${Math.round(x * 100)}%`;

/** "At risk" badge with the projected fill, for shifts the forecast flags. */
export function RiskBadge({ forecast }: { forecast: ForecastRow | null }) {
  const { t } = useTranslation();
  if (!forecast?.at_risk) return null;
  return (
    <Badge tone="warn" icon="alert">
      {t("org.atRiskBadge", { pct: pct(forecast.projected_fill) })}
    </Badge>
  );
}

/** One plain-language line for why someone was matched. */
function useReasonText() {
  const { t } = useTranslation();
  return (r: MatchReason): string => {
    switch (r.code) {
      case "interest":
        return t("match.reasonInterest", {
          tags: r.tags
            .map((tag) => t(`tags.${tag}`, { defaultValue: tag }).toLowerCase())
            .join(", "),
        });
      case "available":
        return t("match.reasonAvailable");
      case "nearby":
        return t("match.reasonNearby", { km: r.km });
      case "history":
        return t("match.reasonHistory", { count: r.attended });
    }
  };
}

/**
 * Volunteer matching for one shift: the top 10 roster people by the recommendation score,
 * with their two strongest reasons. Rally-run and demo shifts can add someone directly;
 * shifts from an outside site show emails so the organizer can invite people there.
 */
export function MatchDialog({
  shiftId,
  title,
  open,
  onOpenChange,
}: {
  shiftId: number;
  title: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const toast = useToast();
  const errorToast = useErrorToast();
  const reasonText = useReasonText();
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["matches", shiftId],
    queryFn: () => api.suggest_volunteers(shiftId),
    enabled: open,
  });
  const assign = useMutation({
    mutationFn: ({ userId }: { userId: number; name: string }) =>
      api.assign_volunteer(shiftId, userId),
    onSuccess: (_, { name }) => {
      toast({ tone: "ok", title: t("match.added", { name }) });
      void qc.invalidateQueries({ queryKey: ["matches", shiftId] });
      void qc.invalidateQueries({ queryKey: ["event"] });
      void qc.invalidateQueries({ queryKey: ["orgDashboard"] });
    },
    onError: errorToast,
  });
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("match.title")}
      description={t("match.description", { title })}
    >
      {isLoading ? (
        <Loading />
      ) : error || !data ? (
        <ErrorState error={error} onRetry={() => void refetch()} />
      ) : (
        <>
          {!data.can_assign && <p className="mb-3 text-sm text-muted">{t("match.outside")}</p>}
          {data.matches.length === 0 ? (
            <p className="text-muted">{t("match.none")}</p>
          ) : (
            <ol className="divide-y divide-line" aria-label={t("match.listLabel")}>
              {data.matches.map((m, i) => (
                <li
                  key={m.user_id}
                  className="flex flex-wrap items-start justify-between gap-3 py-3"
                >
                  <div className="min-w-0">
                    <p className="font-semibold">
                      <span className="mr-2 text-muted">{i + 1}.</span>
                      <Link to={`/org/roster/${m.user_id}`} className="hover:underline">
                        {m.display_name}
                      </Link>
                    </p>
                    <p className="text-sm text-muted">
                      {t("match.score", { score: m.score })}
                      {m.reliability.counted > 0 &&
                        `, ${t("match.reliability", {
                          attended: m.reliability.attended,
                          counted: m.reliability.counted,
                        })}`}
                    </p>
                    <ul className="mt-1 text-sm">
                      {m.reasons.map((r) => (
                        <li key={r.code}>{reasonText(r)}</li>
                      ))}
                    </ul>
                    {!data.can_assign && m.email && (
                      <p className="mt-1 text-sm text-muted">{m.email}</p>
                    )}
                  </div>
                  {data.can_assign && (
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={assign.isPending || data.open_spots === 0}
                      onClick={() => assign.mutate({ userId: m.user_id, name: m.display_name })}
                      aria-label={t("match.addLabel", { name: m.display_name })}
                    >
                      {t("match.add")}
                    </Button>
                  )}
                </li>
              ))}
            </ol>
          )}
          <p className="mt-4 text-sm text-muted">
            {t("match.excluded", {
              signedUp: data.excluded.signed_up,
              conflict: data.excluded.conflict,
              age: data.excluded.age,
            })}
          </p>
        </>
      )}
    </Dialog>
  );
}
