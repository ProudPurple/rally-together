import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { Icon } from "../components/Icon";
import { Button, Card, ErrorState, Loading, PageHeader } from "../components/ui";
import { useErrorToast } from "../hooks/useApp";
import { formatShift } from "../lib/format";

/**
 * The screen a kiosk QR code opens (rallytogether://checkin?event=ID). It shows the event and
 * the user's shift there today; "Check me in" marks them arrived and verifies their hours.
 */
export default function CheckIn() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const errorToast = useErrorToast();
  const eventId = Number(useParams().id);
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ["checkin", eventId],
    queryFn: () => api.get_checkin(eventId),
  });
  const checkIn = useMutation({
    mutationFn: () => api.self_check_in(eventId),
    onSuccess: () =>
      ["checkin", "hours", "dashboard", "kiosk"].forEach(
        (k) => void qc.invalidateQueries({ queryKey: [k] }),
      ),
    onError: errorToast,
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorState error={error} onRetry={() => void refetch()} />;
  const shift = data.shift;
  const done = shift?.status === "attended";
  return (
    <>
      <PageHeader title={t("checkin.title")} />
      <Card className="max-w-xl" aria-labelledby="checkin-event">
        <h2 id="checkin-event" className="text-2xl">
          {data.title}
        </h2>
        <p className="text-muted">
          {data.org_name}
          {data.location_text && `, ${data.location_text}`}
        </p>
        {!shift ? (
          <p className="mt-4">{t("checkin.notSignedUp")}</p>
        ) : (
          <>
            <p className="mt-4 font-semibold">
              {shift.shift_title}, {formatShift(shift.starts_at, shift.ends_at)}
            </p>
            <p
              role="status"
              className={
                done
                  ? "mt-4 flex items-center gap-2 rounded-lg bg-ok-soft p-4 text-lg font-semibold text-ok"
                  : "sr-only"
              }
            >
              {done && <Icon name="check" className="h-6 w-6" strokeWidth={2.5} />}
              {done ? t("checkin.done") : ""}
            </p>
            {!done && (
              <Button
                className="mt-4 px-8 py-3 text-lg"
                onClick={() => checkIn.mutate()}
                disabled={checkIn.isPending}
              >
                {t("checkin.button")}
              </Button>
            )}
          </>
        )}
        <p className="mt-6">
          <Link to="/hours" className="font-semibold text-accent hover:underline">
            {t("checkin.toHours")}
          </Link>
        </p>
      </Card>
    </>
  );
}
