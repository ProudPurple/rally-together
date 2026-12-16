import type { IconName } from "../components/Icon";

/** Picture tile per category: a soft tint plus an icon, used on cards and suggestion rows. */
const CATEGORY_ART: Record<string, { icon: IconName; tint: string }> = {
  "Food security": { icon: "basket", tint: "bg-warn-soft text-warn" },
  "Animal care": { icon: "paw", tint: "bg-ok-soft text-ok" },
  Education: { icon: "book", tint: "bg-accent-soft text-accent-strong" },
};
const DEFAULT_ART: { icon: IconName; tint: string } = { icon: "heart", tint: "bg-sunken text-ink" };

/** Icon and tint for an opportunity category, with a neutral heart for anything else. */
export function categoryArt(category: string | null | undefined): {
  icon: IconName;
  tint: string;
} {
  return (category && CATEGORY_ART[category]) || DEFAULT_ART;
}
