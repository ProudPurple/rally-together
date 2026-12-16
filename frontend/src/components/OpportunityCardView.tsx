import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import type { OpportunityCard } from "../api/types";
import { formatShift } from "../lib/format";
import { SourceBadge, SpotsBadge } from "./badges";
import { categoryArt } from "../lib/categoryArt";
import { Icon } from "./Icon";
import { Badge } from "./ui";

/** One opportunity card; the whole title is the link, so keyboard users get one tab stop per card. */
export function OpportunityCardView({
  card,
  headingLevel = 2,
}: {
  card: OpportunityCard;
  headingLevel?: 2 | 3;
}) {
  const { t } = useTranslation();
  const H = headingLevel === 2 ? "h2" : "h3";
  const art = categoryArt(card.category);
  return (
    <article className="group relative flex flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-card transition-transform focus-within:ring-[3px] focus-within:ring-[var(--color-focus)] hover:-translate-y-0.5">
      <div className={`relative grid h-44 place-items-center ${art.tint}`}>
        <Icon name={art.icon} className="h-28 w-28" strokeWidth={1.4} />
        <div className="absolute top-3 left-3">
          <SourceBadge type={card.source_type} />
        </div>
      </div>
      <div className="flex flex-1 flex-col gap-1.5 p-5">
        <p className="text-sm font-medium text-muted">{card.org_name}</p>
        <H className="font-display text-xl leading-snug font-semibold">
          <Link
            to={`/opportunity/${card.id}`}
            className="text-ink after:absolute after:inset-0 after:content-[''] hover:underline focus-visible:outline-none"
          >
            {card.title}
          </Link>
        </H>
        {card.next_shift && (
          <p className="text-sm text-ink">
            {t("discover.next", {
              when: formatShift(card.next_shift.starts_at, card.next_shift.ends_at),
            })}
          </p>
        )}
        <div className="mt-auto flex flex-wrap items-center gap-2 pt-3">
          <SpotsBadge open={card.open_spots_total} />
          {card.min_age && <Badge>{t("discover.minAge", { age: card.min_age })}</Badge>}
          <span className="text-sm text-muted">
            {t("discover.shifts", { count: card.upcoming_shifts })}
          </span>
        </div>
      </div>
    </article>
  );
}

/** Compact suggestion row for Home: icon chip, title link, organization, next shift and spots. */
export function OpportunityRow({ card }: { card: OpportunityCard }) {
  const art = categoryArt(card.category);
  return (
    <li className="relative flex gap-4 rounded-lg border border-line bg-surface p-4 shadow-card focus-within:ring-[3px] focus-within:ring-[var(--color-focus)]">
      <span
        aria-hidden="true"
        className={`grid h-12 w-12 shrink-0 place-items-center rounded-md ${art.tint}`}
      >
        <Icon name={art.icon} className="h-7 w-7" strokeWidth={1.8} />
      </span>
      <div className="min-w-0 flex-1">
        <h3 className="leading-snug font-semibold">
          <Link
            to={`/opportunity/${card.id}`}
            className="text-ink after:absolute after:inset-0 after:content-[''] hover:underline focus-visible:outline-none"
          >
            {card.title}
          </Link>
        </h3>
        <p className="text-sm text-muted">
          {[
            card.org_name,
            card.next_shift && formatShift(card.next_shift.starts_at, card.next_shift.ends_at),
          ]
            .filter(Boolean)
            .join(", ")}
        </p>
      </div>
      <div className="shrink-0 self-center">
        <SpotsBadge open={card.open_spots_total} />
      </div>
    </li>
  );
}
