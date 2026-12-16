import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router-dom";
import { api, usingMock } from "../api/client";
import { useAppState, useErrorToast } from "../hooks/useApp";
import { Icon } from "./Icon";

/** Status banners shown above every screen: offline, sources needing repair, demo data. */
export function Banners() {
  const { t } = useTranslation();
  const { data: app } = useAppState();
  const location = useLocation();
  const [mock, setMock] = useState(false);
  useEffect(() => {
    void usingMock().then(setMock);
  }, []);
  return (
    <>
      {app?.offline && (
        <p
          role="status"
          className="flex items-center justify-center gap-2 border-b border-warn bg-warn-soft px-6 py-2 text-center text-sm font-medium text-warn"
        >
          <Icon name="alert" className="h-4 w-4 shrink-0" />
          {t("app.offlineBanner")}
        </p>
      )}
      {app && app.needs_repair.length > 0 && (
        <p
          role="status"
          className="flex flex-wrap items-center justify-center gap-2 border-b border-warn bg-warn-soft px-6 py-2 text-center text-sm font-medium text-warn"
        >
          <Icon name="wrench" className="h-4 w-4 shrink-0" />
          {t("app.repairBanner", {
            count: app.needs_repair.length,
            labels: app.needs_repair.map((x) => x.label).join(", "),
          })}
          {location.pathname !== "/sources" && (
            <Link to="/sources" className="font-semibold underline">
              {t("app.repairOpen")}
            </Link>
          )}
        </p>
      )}
      {(app?.demo || mock) && (
        <p className="bg-accent-soft px-6 py-2 text-center text-sm font-medium text-accent-strong">
          {mock ? t("app.mockBanner") : t("app.demoBanner")}
        </p>
      )}
    </>
  );
}

/**
 * Switches between the desktop layout and mobile view. In the desktop app the window also
 * resizes to phone size, so every screen uses its real small-screen layout.
 */
export function ViewToggle({
  mobile,
  withLabel = false,
}: {
  mobile: boolean;
  withLabel?: boolean;
}) {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const errorToast = useErrorToast();
  const toggle = useMutation({
    mutationFn: () => api.update_settings({ mobile_view: !mobile }),
    onSuccess: (s) => qc.setQueryData(["settings"], s),
    onError: errorToast,
  });
  const label = mobile ? t("app.desktopView") : t("app.mobileView");
  if (withLabel)
    return (
      <button
        type="button"
        onClick={() => toggle.mutate()}
        className="flex w-full items-center gap-3 rounded-lg px-4 py-3 text-left font-medium text-ink hover:bg-sunken"
      >
        <Icon name={mobile ? "monitor" : "phone"} className="h-5 w-5" />
        {label}
      </button>
    );
  return (
    <button
      type="button"
      onClick={() => toggle.mutate()}
      aria-label={label}
      title={label}
      className="grid h-10 w-10 place-items-center rounded-full border border-line bg-surface text-ink shadow-card hover:bg-sunken"
    >
      <Icon name={mobile ? "monitor" : "phone"} className="h-5 w-5" />
    </button>
  );
}
