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
    <article className="group relative flex flex-col rounded-lg border border-line bg-surface p-5 shadow-card transition-colors focus-within:ring-[3px] focus-within:ring-[var(--color-focus)] hover:border-field">
      <div className="mb-3 flex items-start justify-between gap-3">
        <span
          aria-hidden="true"
          className={`grid h-10 w-10 shrink-0 place-items-center rounded-md ${art.tint}`}
        >
          <Icon name={art.icon} className="h-5 w-5" />
        </span>
        <SourceBadge type={card.source_type} />
      </div>
      <div className="flex flex-1 flex-col gap-1">
        <p className="text-sm font-medium text-muted">{card.org_name}</p>
        <H className="text-lg leading-snug font-semibold">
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
    <li className="relative flex items-center gap-4 px-5 py-3.5 focus-within:ring-[3px] focus-within:ring-[var(--color-focus)] focus-within:ring-inset hover:bg-sunken">
      <span
        aria-hidden="true"
        className={`grid h-10 w-10 shrink-0 place-items-center rounded-md ${art.tint}`}
      >
        <Icon name={art.icon} className="h-5 w-5" />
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
      <div className="shrink-0">
        <SpotsBadge open={card.open_spots_total} />
      </div>
    </li>
  );
}
