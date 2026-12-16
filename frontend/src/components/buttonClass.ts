/** Look of a button: filled, outlined, text-only or destructive. */
export type Variant = "primary" | "secondary" | "ghost" | "danger";
const VARIANTS: Record<Variant, string> = {
  primary: "bg-accent text-accent-ink hover:bg-accent-strong border border-accent shadow-sm",
  secondary: "bg-surface text-accent border border-accent hover:bg-accent-soft",
  ghost: "bg-transparent text-accent hover:bg-accent-soft border border-transparent",
  danger: "bg-transparent text-danger border border-danger hover:bg-danger-soft",
};

/** Classes for a button-looking element, shared by <Button> and router links styled as buttons. */
export function buttonClass(variant: Variant = "primary", size: "sm" | "md" = "md"): string {
  const pad = size === "sm" ? "px-3.5 py-1 text-sm" : "px-5 py-2.5";
  return `inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${pad} ${VARIANTS[variant]}`;
}
