import { useId } from "react";

const TILE = "#2F7BEA";
const NAVY = "#163255";

/**
 * Rally Together's mark: two linked rings, one white and one navy, woven so each passes over
 * the other once (white over navy at the top crossing, navy over white at the bottom).
 * The weave is made by drawing the navy ring with a tile-colored gap around it, then redrawing
 * the white ring (with its own gap) clipped to the top half, which holds only the top crossing.
 * Whole strokes are redrawn instead of short arcs, so there are no arc ends to leave notches.
 * Colors are fixed brand colors so the mark looks the same in every theme. The same drawing is
 * public/favicon.svg.
 */
export function Logo({ className = "h-9 w-9" }: { className?: string }) {
  const clip = `logo-top-${useId().replace(/:/g, "")}`;
  return (
    <svg viewBox="0 0 48 48" className={className} aria-hidden="true" focusable="false">
      <defs>
        <clipPath id={clip}>
          <rect width="48" height="24" />
        </clipPath>
      </defs>
      <rect width="48" height="48" rx="13" fill={TILE} />
      <g fill="none">
        <circle cx="19" cy="24" r="9.5" stroke="#FFFFFF" strokeWidth="4.5" />
        <circle cx="29" cy="24" r="9.5" stroke={TILE} strokeWidth="8" />
        <circle cx="29" cy="24" r="9.5" stroke={NAVY} strokeWidth="4.5" />
        <g clipPath={`url(#${clip})`}>
          <circle cx="19" cy="24" r="9.5" stroke={TILE} strokeWidth="8" />
          <circle cx="19" cy="24" r="9.5" stroke="#FFFFFF" strokeWidth="4.5" />
        </g>
      </g>
    </svg>
  );
}
