/**
 * Each signup site keeps one color everywhere it appears (calendar chips, list dots, badges),
 * the way Google Calendar colors each calendar. Values live in styles/index.css as
 * --color-src-*, so every theme (high contrast included) can override them.
 */
const SOURCE_KEY: Record<string, string> = {
  signupgenius_web: "signupgenius",
  signupgenius_api: "signupgenius",
  signupcom: "signupcom",
  googleforms: "googleforms",
  ical_feed: "ical",
  csv: "csv",
  rally: "rally",
};

/** CSS color value for a source type, falling back to the neutral "added here" color. */
export function sourceColor(sourceType: string | null | undefined): string {
  const key = (sourceType && SOURCE_KEY[sourceType]) || "rally";
  return `var(--color-src-${key})`;
}
