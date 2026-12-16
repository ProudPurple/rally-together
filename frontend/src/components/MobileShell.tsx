import * as RadixDialog from "@radix-ui/react-dialog";
import { motion } from "motion/react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import type { Mode } from "../api/types";
import { useSetMode } from "../hooks/useApp";
import { Banners, ViewToggle } from "./Banners";
import { Icon, type IconName } from "./Icon";
import { Logo } from "./Logo";

type Tab = readonly [to: string, label: string, icon: IconName];

// Four tabs plus More, like a phone app. Everything else lives in the More sheet.
const VOLUNTEER_TABS: Tab[] = [
  ["/", "nav.home", "home"],
  ["/discover", "nav.discover", "search"],
  ["/calendar", "nav.calendarShort", "calendar"],
  ["/hours", "nav.hoursShort", "clock"],
];
const ORGANIZER_TABS: Tab[] = [
  ["/org", "nav.dashboardShort", "grid"],
  ["/org/events", "nav.eventsShort", "calendar"],
  ["/org/roster", "nav.rosterShort", "users"],
  ["/org/kiosk", "nav.kioskShort", "qr"],
];
const MORE_LINKS: Tab[] = [
  ["/reports", "nav.reports", "book"],
  ["/sources", "nav.sources", "external"],
  ["/settings", "nav.settings", "pencil"],
];

/**
 * Mobile view in the Slate workspace style: a slim top bar with the logo and Help, the page
 * in one column, and a bottom tab bar where the active tab gets a cobalt tile that slides between tabs.
 * Mode switching, Reports, Sources, Settings and the way back to desktop sit in "More".
 */
export function MobileShell({ mode, helpLink }: { mode: Mode; helpLink: string }) {
  const { t } = useTranslation();
  const [more, setMore] = useState(false);
  const tabs = mode === "organizer" ? ORGANIZER_TABS : VOLUNTEER_TABS;
  return (
    <div className="min-h-screen bg-page text-ink">
      <a
        href="#main"
        className="sr-only z-50 rounded bg-accent px-3 py-2 text-accent-ink focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        {t("app.skipToContent")}
      </a>
      <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-line bg-page/95 px-4 py-3 backdrop-blur">
        <Link
          to={mode === "organizer" ? "/org" : "/"}
          className="flex min-w-0 items-center gap-2 rounded-md text-ink"
        >
          <Logo className="h-9 w-9 shrink-0" />
          <span className="truncate text-lg font-semibold">{t("app.name")}</span>
        </Link>
        <Link
          to={helpLink}
          data-tour="help"
          aria-label={t("nav.helpButton")}
          title={t("nav.helpButton")}
          className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-line bg-surface text-accent shadow-card hover:bg-accent-soft"
        >
          <Icon name="questionMark" className="h-5 w-5" strokeWidth={2.4} />
        </Link>
      </header>
      <Banners />
      <main id="main" data-tour="main" tabIndex={-1} className="mobile-main px-4 pt-1 pb-28">
        <Outlet />
      </main>
      <nav
        aria-label={t("nav.label")}
        data-tour="nav"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface px-2 pt-2 pb-3 shadow-[0_-4px_20px_rgba(20,27,38,0.08)]"
      >
        <ul className="grid grid-cols-5">
          {tabs.map(([to, key, icon]) => (
            <li key={to}>
              <NavLink to={to} end className="group flex flex-col items-center gap-1 py-1">
                {({ isActive }) => (
                  <>
                    <span
                      className={`relative grid h-8 w-14 place-items-center rounded-md ${isActive ? "text-accent-ink" : "text-ink group-hover:bg-sunken"}`}
                    >
                      {isActive && (
                        <motion.span
                          layoutId="tab-active"
                          aria-hidden="true"
                          className="absolute inset-0 rounded-md bg-accent"
                          transition={{ type: "spring", stiffness: 500, damping: 40 }}
                        />
                      )}
                      <Icon name={icon} className="relative h-5 w-5" />
                    </span>
                    <span
                      className={`text-xs ${isActive ? "font-bold text-ink" : "font-medium text-muted"}`}
                    >
                      {t(key)}
                    </span>
                  </>
                )}
              </NavLink>
            </li>
          ))}
          <li>
            <button
              type="button"
              onClick={() => setMore(true)}
              aria-haspopup="dialog"
              className="group flex w-full flex-col items-center gap-1 py-1"
            >
              <span className="grid h-8 w-14 place-items-center rounded-md text-ink group-hover:bg-sunken">
                <Icon name="menu" className="h-5 w-5" />
              </span>
              <span className="text-xs font-medium text-muted">{t("nav.more")}</span>
            </button>
          </li>
        </ul>
      </nav>
      <MoreSheet open={more} onOpenChange={setMore} mode={mode} />
    </div>
  );
}

/** Bottom sheet with the mode switch, the remaining screens and the desktop view switch. */
function MoreSheet({
  open,
  onOpenChange,
  mode,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  mode: Mode;
}) {
  const { t } = useTranslation();
  const setMode = useSetMode();
  const navigate = useNavigate();
  const close = () => onOpenChange(false);
  return (
    <RadixDialog.Root open={open} onOpenChange={onOpenChange}>
      <RadixDialog.Portal>
        <RadixDialog.Overlay className="fixed inset-0 z-40 bg-black/50" />
        <RadixDialog.Content aria-describedby={undefined} asChild>
          <motion.div
            initial={{ y: "100%" }}
            animate={{ y: 0 }}
            transition={{ type: "spring", stiffness: 420, damping: 40 }}
            className="fixed inset-x-0 bottom-0 z-50 max-h-[85vh] overflow-y-auto rounded-t-3xl bg-surface px-4 pt-3 pb-6 text-ink shadow-2xl"
          >
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-line" aria-hidden="true" />
            <div className="mb-4 flex items-center justify-between">
              <RadixDialog.Title className="text-xl font-semibold">
                {t("nav.more")}
              </RadixDialog.Title>
              <RadixDialog.Close
                className="grid h-10 w-10 place-items-center rounded-full text-muted hover:bg-sunken hover:text-ink"
                aria-label={t("common.close")}
              >
                <Icon name="close" className="h-5 w-5" />
              </RadixDialog.Close>
            </div>
            <div
              role="group"
              aria-label={t("nav.modeLabel")}
              className="mb-4 grid grid-cols-2 gap-1 rounded-md bg-sunken p-1"
            >
              {(["volunteer", "organizer"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={mode === m}
                  onClick={() =>
                    setMode.mutate(m, {
                      onSuccess: () => {
                        close();
                        navigate(m === "organizer" ? "/org" : "/");
                      },
                    })
                  }
                  className={`rounded-sm px-2 py-2 font-semibold ${mode === m ? "bg-accent text-accent-ink shadow-card" : "text-ink hover:bg-surface"}`}
                >
                  {t(`nav.${m}`)}
                </button>
              ))}
            </div>
            <ul className="divide-y divide-line rounded-lg border border-line">
              {MORE_LINKS.map(([to, key, icon]) => (
                <li key={to}>
                  <Link
                    to={to}
                    onClick={close}
                    className="flex items-center gap-3 px-4 py-3 font-medium text-ink hover:bg-sunken"
                  >
                    <Icon name={icon} className="h-5 w-5" />
                    <span className="flex-1">{t(key)}</span>
                    <Icon name="chevronRight" className="h-4 w-4 text-muted" />
                  </Link>
                </li>
              ))}
            </ul>
            <div className="mt-3">
              <ViewToggle mobile withLabel />
            </div>
          </motion.div>
        </RadixDialog.Content>
      </RadixDialog.Portal>
    </RadixDialog.Root>
  );
}
