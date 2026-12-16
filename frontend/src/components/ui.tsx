import {
  forwardRef,
  useId,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
} from "react";
import { motion } from "motion/react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { buttonClass, type Variant } from "./buttonClass";
import { Icon, type IconName } from "./Icon";

/** Button with the app's variants; always has a visible focus ring from the global style. */
export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: "sm" | "md" }
>(function Button(
  { variant = "primary", size = "md", className = "", type = "button", ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={`${buttonClass(variant, size)} ${className}`}
      {...props}
    />
  );
});

/** White tile with 12px corners, a hairline border and a soft tinted shadow. */
export function Card({
  children,
  className = "",
  as: Tag = "section",
  rise,
  ...rest
}: {
  children: ReactNode;
  className?: string;
  as?: "section" | "div" | "article" | "li";
  /** Position in a grid of tiles: the tile fades up after the ones before it. */
  rise?: number;
  "aria-labelledby"?: string;
}) {
  const classes = `rounded-lg border border-line bg-surface p-5 shadow-card ${className}`;
  if (rise === undefined)
    return (
      <Tag className={classes} {...rest}>
        {children}
      </Tag>
    );
  const Moving = motion[Tag];
  return (
    <Moving
      className={classes}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1], delay: rise * 0.05 }}
      {...rest}
    >
      {children}
    </Moving>
  );
}

type Tone = "neutral" | "accent" | "ok" | "warn" | "danger";
const TONES: Record<Tone, string> = {
  neutral: "bg-sunken text-ink border-transparent",
  accent: "bg-accent-soft text-accent-strong border-transparent",
  ok: "bg-ok-soft text-ok border-ok",
  warn: "bg-warn-soft text-warn border-warn",
  danger: "bg-danger-soft text-danger border-danger",
};

/** Small labelled pill. Always carries text, so color is never the only signal. */
export function Badge({
  tone = "neutral",
  children,
  icon,
}: {
  tone?: Tone;
  children: ReactNode;
  icon?: IconName;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border whitespace-nowrap px-2.5 py-0.5 text-xs font-semibold ${TONES[tone]}`}
    >
      {icon && <Icon name={icon} className="h-3.5 w-3.5" strokeWidth={2.5} />}
      {children}
    </span>
  );
}

/** Message shown when a list is empty, with what to do next. */
export function EmptyState({ title, action }: { title: string; action?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-field bg-surface p-10 text-center">
      <p className="text-ink">{title}</p>
      {action && <div className="mt-3 flex justify-center">{action}</div>}
    </div>
  );
}

/** Crumb for the page header. */
export interface Crumb {
  label: string;
  to?: string;
}

/** Page title with breadcrumbs and optional actions; owns the page's single h1. */
export function PageHeader({
  title,
  crumbs = [],
  actions,
}: {
  title: string;
  crumbs?: Crumb[];
  actions?: ReactNode;
}) {
  const { t } = useTranslation();
  return (
    <header className="mt-2 mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        {crumbs.length > 0 && (
          <nav aria-label={t("nav.breadcrumbs")} className="mb-1 text-sm text-muted">
            <ol className="flex flex-wrap gap-1">
              {crumbs.map((c, i) => (
                <li key={c.label} className="flex gap-1">
                  {c.to ? (
                    <Link to={c.to} className="text-accent underline">
                      {c.label}
                    </Link>
                  ) : (
                    <span aria-current="page">{c.label}</span>
                  )}
                  {i < crumbs.length - 1 && <span aria-hidden="true">/</span>}
                </li>
              ))}
            </ol>
          </nav>
        )}
        <h1 className="text-3xl text-ink md:text-4xl">{title}</h1>
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

/** Loading placeholder announced to screen readers. */
export function Loading() {
  const { t } = useTranslation();
  return (
    <div role="status" className="space-y-3" aria-live="polite">
      <span className="sr-only">{t("app.loading")}</span>
      {[0, 1, 2].map((i) => (
        <div key={i} className="h-20 animate-pulse rounded-lg bg-sunken" />
      ))}
    </div>
  );
}

/** Error panel with a retry button. */
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useTranslation();
  return (
    <div role="alert" className="rounded-lg border border-danger bg-danger-soft p-4 text-danger">
      <p className="font-semibold">{t("common.errorTitle")}</p>
      <p>{error instanceof Error ? error.message : String(error)}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" className="mt-2" onClick={onRetry}>
          {t("common.retry")}
        </Button>
      )}
    </div>
  );
}

interface FieldProps {
  label: string;
  error?: string | null;
  help?: string;
  optional?: boolean;
}

/** Labelled text input with help and error text wired to aria-describedby. */
export function TextField({
  label,
  error,
  help,
  optional,
  id,
  ...input
}: FieldProps & InputHTMLAttributes<HTMLInputElement>) {
  const { t } = useTranslation();
  const autoId = useId();
  const fieldId = id ?? autoId;
  const describedBy =
    [help ? `${fieldId}-help` : "", error ? `${fieldId}-err` : ""].filter(Boolean).join(" ") ||
    undefined;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={fieldId} className="font-medium text-ink">
        {label}{" "}
        {optional && (
          <span className="text-sm font-normal text-muted">({t("common.optional")})</span>
        )}
      </label>
      <input
        id={fieldId}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        className={`rounded-md border bg-surface px-4 py-2.5 text-ink ${error ? "border-2 border-danger" : "border-field"}`}
        {...input}
      />
      {help && (
        <p id={`${fieldId}-help`} className="text-sm text-muted">
          {help}
        </p>
      )}
      {error && (
        <p
          id={`${fieldId}-err`}
          className="flex items-center gap-1.5 text-sm font-medium text-danger"
        >
          <Icon name="alert" />
          {error}
        </p>
      )}
    </div>
  );
}

/** Labelled select. */
export function SelectField({
  label,
  error,
  help,
  id,
  children,
  ...select
}: FieldProps & SelectHTMLAttributes<HTMLSelectElement>) {
  const autoId = useId();
  const fieldId = id ?? autoId;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={fieldId} className="font-medium text-ink">
        {label}
      </label>
      <select
        id={fieldId}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${fieldId}-err` : help ? `${fieldId}-help` : undefined}
        className={`rounded-md border bg-surface px-4 py-2.5 text-ink ${error ? "border-2 border-danger" : "border-field"}`}
        {...select}
      >
        {children}
      </select>
      {help && (
        <p id={`${fieldId}-help`} className="text-sm text-muted">
          {help}
        </p>
      )}
      {error && (
        <p
          id={`${fieldId}-err`}
          className="flex items-center gap-1.5 text-sm font-medium text-danger"
        >
          <Icon name="alert" />
          {error}
        </p>
      )}
    </div>
  );
}

/** Checkbox with its label. */
export function Checkbox({
  label,
  help,
  ...input
}: { label: string; help?: string } & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div className="flex items-start gap-2">
      <input
        id={id}
        type="checkbox"
        className="mt-1 h-4 w-4 shrink-0 accent-[var(--color-accent)]"
        aria-describedby={help ? `${id}-help` : undefined}
        {...input}
      />
      <div>
        <label htmlFor={id} className="text-ink">
          {label}
        </label>
        {help && (
          <p id={`${id}-help`} className="text-sm text-muted">
            {help}
          </p>
        )}
      </div>
    </div>
  );
}

/** Circular progress meter with the value also written as text. `onHero` styles it for the Home welcome panel. */
export function ProgressRing({
  value,
  max,
  label,
  onHero = false,
  size = 112,
}: {
  value: number;
  max: number;
  label: string;
  onHero?: boolean;
  /** Diameter in pixels; tiles use a smaller ring than a full-width panel. */
  size?: number;
}) {
  const pct = max > 0 ? Math.min(1, value / max) : 0;
  const r = 40;
  const c = 2 * Math.PI * r;
  const ink = onHero ? "var(--color-hero-ink)" : "var(--color-ink)";
  return (
    <div className="flex items-center gap-4">
      <svg width={size} height={size} viewBox="0 0 100 100" role="img" aria-label={label}>
        <circle
          cx="50"
          cy="50"
          r={r}
          fill="none"
          stroke={onHero ? "var(--color-surface)" : "var(--color-sunken)"}
          strokeWidth="11"
        />
        <circle
          cx="50"
          cy="50"
          r={r}
          fill="none"
          stroke="var(--color-bright)"
          strokeWidth="11"
          strokeDasharray={`${c * pct} ${c}`}
          strokeLinecap="round"
          transform="rotate(-90 50 50)"
        />
        <text x="50" y="56" textAnchor="middle" fontSize="18" fontWeight="700" fill={ink}>
          {Math.round(pct * 100)}%
        </text>
      </svg>
      <p className={onHero ? "text-lg text-hero-muted" : "text-muted"}>{label}</p>
    </div>
  );
}
