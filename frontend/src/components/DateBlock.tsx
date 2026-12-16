import i18n from "../i18n";

/**
 * Calendar-style date block (weekday over day number), the way Google Calendar labels a day.
 * The full date is in the accessible name; the short parts are visual only.
 */
export function DateBlock({ iso }: { iso: string }) {
  const d = new Date(iso);
  const lang = i18n.language;
  const weekday = d.toLocaleDateString(lang, { weekday: "short" });
  const day = d.toLocaleDateString(lang, { day: "numeric" });
  const month = d.toLocaleDateString(lang, { month: "short" });
  const full = d.toLocaleDateString(lang, { weekday: "long", month: "long", day: "numeric" });
  return (
    <div className="flex w-12 shrink-0 flex-col items-center leading-none" title={full}>
      <span className="sr-only">{full}</span>
      <span aria-hidden="true" className="text-[0.8125rem] font-semibold text-muted uppercase">
        {weekday}
      </span>
      <span aria-hidden="true" className="tabular mt-1 text-2xl font-semibold text-ink">
        {day}
      </span>
      <span aria-hidden="true" className="mt-0.5 text-[0.8125rem] text-muted">
        {month}
      </span>
    </div>
  );
}
