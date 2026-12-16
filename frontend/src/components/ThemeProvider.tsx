import { useQuery } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { useEffect, type ReactNode } from "react";
import { api } from "../api/client";
import i18n from "../i18n";

/**
 * Applies theme, text size, motion and language settings to the document. Motion's own
 * animations follow the Reduce motion setting ("always") or else the Windows setting ("user").
 */
export function ThemeProvider({ children }: { children: ReactNode }) {
  const { data } = useQuery({ queryKey: ["settings"], queryFn: () => api.get_settings() });
  useEffect(() => {
    if (!data) return;
    const root = document.documentElement;
    root.dataset.theme = data.theme;
    root.dataset.reducedMotion = String(data.reduced_motion);
    root.dataset.readableFont = String(data.readable_font);
    root.dataset.focusAlways = String(data.focus_always);
    root.style.fontSize = `${data.text_size}%`;
    root.lang = data.language;
    if (i18n.language !== data.language) void i18n.changeLanguage(data.language);
  }, [data]);
  return (
    <MotionConfig reducedMotion={data?.reduced_motion ? "always" : "user"}>{children}</MotionConfig>
  );
}
