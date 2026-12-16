import { useTranslation } from "react-i18next";
import type { SourceStatus, VerificationMethod } from "../api/types";
import { Badge } from "./ui";

/** Which site an opening came from. */
export function SourceBadge({ type }: { type: string }) {
  const { t } = useTranslation();
  return <Badge tone="accent">{t(`sourceTypes.${type}`, { defaultValue: type })}</Badge>;
}

/** How an hours entry was verified (icon + text, never color alone). */
export function VerificationBadge({ method }: { method: VerificationMethod }) {
  const { t } = useTranslation();
  return method === "self" ? (
    <Badge tone="neutral" icon="pencil">
      {t("hours.method.self")}
    </Badge>
  ) : (
    <Badge tone="ok" icon="check">
      {t("hours.method.verified")}
    </Badge>
  );
}

/** Health of a source. */
export function StatusBadge({ status }: { status: SourceStatus }) {
  const { t } = useTranslation();
  const tone = status === "ok" ? "ok" : status === "failing" ? "warn" : "danger";
  const icon = status === "ok" ? "check" : "alert";
  return (
    <Badge tone={tone} icon={icon}>
      {t(`sources.status.${status}`)}
    </Badge>
  );
}

/** Open spots for a shift. */
export function SpotsBadge({ open }: { open: number | null }) {
  const { t } = useTranslation();
  if (open === null) return <Badge>{t("common.spotsUnknown")}</Badge>;
  if (open === 0) return <Badge tone="warn">{t("common.full")}</Badge>;
  return <Badge tone="ok">{t("common.spotsOpen", { count: open })}</Badge>;
}
