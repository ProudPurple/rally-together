import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { api, ApiError } from "../api/client";
import { onRallyEvent } from "../api/events";
import type { Mode } from "../api/types";
import { useToast } from "./useToast";
import { formatShift } from "../lib/format";

/** App state (setup status, mode, demo flag). */
export function useAppState() {
  return useQuery({ queryKey: ["app"], queryFn: () => api.get_app_state() });
}

/** Switch Volunteer/Organizer mode and refresh the shell. */
export function useSetMode() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (mode: Mode) => api.set_mode(mode),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["app"] }),
  });
}

/** Toast helper for errors from the bridge (shows the backend's friendly message). */
export function useErrorToast() {
  const toast = useToast();
  const { t } = useTranslation();
  return (err: unknown) =>
    toast({ tone: "error", title: err instanceof ApiError ? err.message : t("errors.INTERNAL") });
}

const DATA_KEYS = [
  ["feed"],
  ["dashboard"],
  ["opportunity"],
  ["signups"],
  ["sources"],
  ["hours"],
  ["goals"],
  ["orgDashboard"],
  ["events"],
];

/** Observer side of pushed events: show a toast and refetch what the event affects. */
export function useRallyEvents() {
  const qc = useQueryClient();
  const toast = useToast();
  const { t } = useTranslation();
  useEffect(
    () =>
      onRallyEvent(({ name, payload }) => {
        const p = payload as Record<string, string | number | null>;
        const label = String(p.label ?? "");
        switch (name) {
          case "sync.started":
            toast({ tone: "info", title: t("events.syncStarted", { label }) });
            void qc.invalidateQueries({ queryKey: ["sources"] });
            return;
          case "sync.finished":
            toast({
              tone: "ok",
              title: p.changed
                ? t("events.syncFinishedChanges", {
                    label,
                    created: p.created,
                    updated: p.updated,
                    removed: p.removed,
                  })
                : t("events.syncFinished", { label }),
            });
            break;
          case "sync.failed":
            if (p.needs_repair) void qc.invalidateQueries({ queryKey: ["app"] });
            toast({
              tone: "error",
              title: t("events.syncFailed", { label }),
              body: [
                String(p.message ?? ""),
                p.retry_in_s ? t("events.syncRetry", { seconds: p.retry_in_s }) : "",
              ]
                .join(" ")
                .trim(),
            });
            void qc.invalidateQueries({ queryKey: ["sources"] });
            return;
          case "slot.opened":
            toast({
              tone: "ok",
              title:
                p.reason === "new"
                  ? t("events.newShift", { title: p.title })
                  : t("events.slotOpened", { title: p.title }),
              body: t("events.slotOpenedBody", {
                org: p.org_name,
                when: p.starts_at
                  ? formatShift(String(p.starts_at), String(p.starts_at)).split(" - ")[0]
                  : "",
              }),
            });
            break;
          case "shift.changed":
            toast({ tone: "info", title: t("events.shiftChanged") });
            break;
          case "shift.removed":
            toast({ tone: "warn", title: t("events.shiftRemoved") });
            break;
          case "forecast.at_risk":
            toast({
              tone: "warn",
              title: t("events.atRisk", { title: p.title }),
              body: t("events.atRiskBody", {
                org: p.org_name,
                pct: Math.round(Number(p.projected_fill ?? 0) * 100),
              }),
            });
            void qc.invalidateQueries({ queryKey: ["orgDashboard"] });
            return;
          case "network.status":
            // The shell's offline banner reads this from the app state.
            void qc.invalidateQueries({ queryKey: ["app"] });
            return;
          case "data.restored":
            toast({ tone: "ok", title: t("events.restored") });
            void qc.invalidateQueries();
            return;
          case "test.ping":
            toast({ tone: "info", title: t("events.testTitle"), body: t("events.test") });
            return;
          default:
            return;
        }
        DATA_KEYS.forEach((queryKey) => void qc.invalidateQueries({ queryKey }));
      }),
    [qc, toast, t],
  );
}
