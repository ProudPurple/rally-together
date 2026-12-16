import { useTranslation } from "react-i18next";
import type { SourceStatus, VerificationMethod } from "../api/types";
import { sourceColor } from "../lib/sourceColor";
import { Badge } from "./ui";

/** Which site an opening came from: the site's own color dot plus its name. */
export function SourceBadge({ type }: { type: string }) {
  const { t } = useTranslation();
  return (
    <span className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-2 py-0.5 text-[0.8125rem] font-semibold whitespace-nowrap text-ink">
      <SourceDot type={type} />
      {t(`sourceTypes.${type}`, { defaultValue: type })}
    </span>
  );
}

/** A small round swatch in a source's color; always next to text naming the source. */
export function SourceDot({
  type,
  className = "h-2.5 w-2.5",
}: {
  type: string;
  className?: string;
}) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block shrink-0 rounded-full ${className}`}
      style={{ background: sourceColor(type) }}
    />
  );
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
