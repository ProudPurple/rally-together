import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { Logo } from "./Logo";
import { Banners, ViewToggle } from "./Banners";
import { MobileShell } from "./MobileShell";
import { TourProvider } from "./Tour";
import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { motion } from "motion/react";
import { Icon, type IconName } from "./Icon";
import type { Mode } from "../api/types";
import { useAppState, useSetMode } from "../hooks/useApp";
import { useShortcuts } from "../hooks/useShortcuts";

// Sidebar links per mode, each with its icon; the mobile tab bar has its own shorter list.
type NavItem = readonly [to: string, label: string, icon: IconName];
const VOLUNTEER_NAV: NavItem[] = [
  ["/", "nav.home", "home"],
  ["/discover", "nav.discover", "search"],
  ["/calendar", "nav.calendar", "calendar"],
  ["/hours", "nav.hours", "clock"],
  ["/reports", "nav.reports", "chart"],
  ["/sources", "nav.sources", "link"],
];
const ORGANIZER_NAV: NavItem[] = [
  ["/org", "nav.orgDashboard", "grid"],
  ["/org/events", "nav.events", "calendar"],
  ["/org/roster", "nav.roster", "users"],
  ["/org/kiosk", "nav.kiosk", "qr"],
  ["/reports", "nav.reports", "chart"],
  ["/sources", "nav.sources", "link"],
];
const SHARED_NAV: NavItem[] = [
  ["/help", "nav.help", "help"],
  ["/settings", "nav.settings", "gear"],
];

// The current page's link sits on a raised white tile with blue text and a bolder icon, so the
// state reads by shape and weight as well as color. The tile is one shared element (layoutId)
// that slides to the new link in 200ms; Reduce motion makes it jump instead.
const linkClass = ({ isActive }: { isActive: boolean }) =>
  `relative flex items-center gap-3 rounded-md px-3 py-2 text-[0.9375rem] font-semibold ${
    isActive ? "text-side-active-ink" : "text-side-ink hover:bg-side-sunken hover:text-side-strong"
  }`;

/** One sidebar link: the sliding tile sits behind its icon and label. */
function SideLink({
  to,
  label,
  icon,
  tour,
}: {
  to: string;
  label: string;
  icon: IconName;
  tour?: string;
}) {
  return (
    <NavLink to={to} end className={linkClass} data-tour={tour}>
      {({ isActive }) => (
        <>
          {isActive && (
            <motion.span
              layoutId="side-active"
              aria-hidden="true"
              className="absolute inset-0 rounded-md border border-side-line bg-side-active shadow-card"
              transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
            />
          )}
          <Icon
            name={icon}
            className="relative h-[18px] w-[18px]"
            strokeWidth={isActive ? 2.4 : 2}
          />
          <span className="relative">{label}</span>
        </>
      )}
    </NavLink>
  );
}

/** App shell: skip link, sidebar with mode switch, top bar with help, and the routed page. */
export function Layout() {
  const { t } = useTranslation();
  const { data: app } = useAppState();
  const setMode = useSetMode();
  const location = useLocation();
  const navigate = useNavigate();
  // The organizer pages always show the organizer sidebar, even when opened from a link.
  const mode: Mode = location.pathname.startsWith("/org")
    ? "organizer"
    : (app?.mode ?? "volunteer");
  const nav = mode === "organizer" ? ORGANIZER_NAV : VOLUNTEER_NAV;
  const helpLink = `/help?from=${encodeURIComponent(location.pathname)}`;
  const openHelp = useCallback(() => navigate(helpLink), [navigate, helpLink]);
  useShortcuts(openHelp, mode === "organizer" ? "/org" : "/");
  const qc = useQueryClient();
  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get_settings(),
  });
  // The tour runs once after setup; finishing or skipping it remembers that (replay from Help).
  const finishTour = useCallback(() => {
    void api.update_settings({ tour_seen: true }).then((s) => qc.setQueryData(["settings"], s));
  }, [qc]);

  const tour = {
    autoStart: !!settings && !settings.tour_seen && !!app?.setup_complete,
    onFinish: finishTour,
  };
  if (settings?.mobile_view)
    return (
      <TourProvider {...tour}>
        <MobileShell mode={mode} helpLink={helpLink} />
      </TourProvider>
    );
  return (
    <TourProvider {...tour}>
      <div className="flex min-h-screen bg-page text-ink">
        <a
          href="#main"
          className="sr-only z-50 rounded bg-accent px-3 py-2 text-accent-ink focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
        >
          {t("app.skipToContent")}
        </a>
        <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col gap-5 border-r border-side-line bg-side px-3 py-5 text-side-ink">
          <Link
            to={mode === "organizer" ? "/org" : "/"}
            className="flex items-center gap-2.5 rounded-md px-1.5 text-side-strong"
          >
            <Logo className="h-8 w-8 shrink-0" />
            <span className="text-[1.0625rem] leading-tight font-semibold">{t("app.name")}</span>
          </Link>
          <div
            role="group"
            data-tour="mode"
            aria-label={t("nav.modeLabel")}
            className="grid grid-cols-2 gap-1 rounded-lg bg-side-sunken p-1"
          >
            {(["volunteer", "organizer"] as const).map((m) => (
              <button
                key={m}
                aria-pressed={mode === m}
                onClick={() =>
                  setMode.mutate(m, { onSuccess: () => navigate(m === "organizer" ? "/org" : "/") })
                }
                className={`rounded-md px-2 py-1.5 text-sm font-semibold ${mode === m ? "bg-side-pick text-side-pick-ink shadow-card" : "text-side-ink hover:text-side-strong"}`}
              >
                {t(`nav.${m}`)}
              </button>
            ))}
          </div>
          <nav
            aria-label={t("nav.label")}
            data-tour="nav"
            className="flex flex-1 flex-col justify-between gap-4"
          >
            <ul className="space-y-1">
              {nav.map(([to, key, icon]) => (
                <li key={to}>
                  <SideLink to={to} label={t(key)} icon={icon} />
                </li>
              ))}
            </ul>
            <ul className="space-y-1 border-t border-side-line pt-4">
              {SHARED_NAV.map(([to, key, icon]) => (
                <li key={to}>
                  <SideLink
                    to={to}
                    label={t(key)}
                    icon={icon}
                    tour={to === "/settings" ? "settings" : undefined}
                  />
                </li>
              ))}
            </ul>
          </nav>
        </aside>
        <div className="flex min-w-0 flex-1 flex-col">
          <Banners />
          <div className="flex justify-end gap-2 px-8 pt-4">
            <ViewToggle mobile={false} />
            <Link
              to={helpLink}
              data-tour="help"
              aria-label={t("nav.helpButton")}
              title={t("nav.helpButton")}
              className="grid h-10 w-10 place-items-center rounded-full border border-line bg-surface text-accent shadow-card hover:bg-accent-soft"
            >
              <Icon name="questionMark" className="h-5 w-5" strokeWidth={2.4} />
            </Link>
          </div>
          <main
            id="main"
            data-tour="main"
            tabIndex={-1}
            className="mx-auto w-full max-w-6xl flex-1 px-8 pb-16"
          >
            <Outlet />
          </main>
        </div>
      </div>
    </TourProvider>
  );
}
