import { useEffect } from "react";
import { useNavigate } from "react-router-dom";

/** Global keyboard shortcuts: g d, g f, g c, g h, / (search) and ? (help for this screen). Ignored while typing. */
export function useShortcuts(onHelp: () => void, homePath: string) {
  const navigate = useNavigate();
  useEffect(() => {
    let pendingG = false;
    let timer = 0;
    const handler = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      if (
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) ||
        target.isContentEditable
      )
        return;
      if (pendingG) {
        pendingG = false;
        const routes: Record<string, string> = {
          d: homePath,
          f: "/discover",
          c: "/calendar",
          h: "/hours",
        };
        const to = routes[e.key];
        if (to) {
          e.preventDefault();
          navigate(to);
        }
        return;
      }
      if (e.key === "g") {
        pendingG = true;
        window.clearTimeout(timer);
        timer = window.setTimeout(() => (pendingG = false), 1200);
      } else if (e.key === "/") {
        const search = document.querySelector<HTMLInputElement>("[data-search]");
        if (search) {
          e.preventDefault();
          search.focus();
        } else {
          e.preventDefault();
          navigate("/discover");
        }
      } else if (e.key === "?") {
        e.preventDefault();
        onHelp();
      }
    };
    window.addEventListener("keydown", handler);
    return () => {
      window.removeEventListener("keydown", handler);
      window.clearTimeout(timer);
    };
  }, [navigate, onHelp, homePath]);
}
