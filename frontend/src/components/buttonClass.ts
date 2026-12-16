/** Look of a button: filled, outlined, text-only or destructive. */
export type Variant = "primary" | "secondary" | "ghost" | "danger";
const VARIANTS: Record<Variant, string> = {
  primary: "bg-accent text-accent-ink hover:bg-accent-strong border border-accent shadow-card",
  secondary: "bg-surface text-ink border border-line shadow-card hover:bg-sunken",
  ghost: "bg-transparent text-accent hover:bg-accent-soft border border-transparent",
  danger: "bg-transparent text-danger border border-danger hover:bg-danger-soft",
};

/** Classes for a button-looking element, shared by <Button> and router links styled as buttons. */
export function buttonClass(variant: Variant = "primary", size: "sm" | "md" = "md"): string {
  const pad = size === "sm" ? "px-3 py-1 text-sm" : "px-4 py-2";
  return `inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${pad} ${VARIANTS[variant]}`;
}
