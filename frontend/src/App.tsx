import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, Suspense, useEffect } from "react";
import { HashRouter, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api } from "./api/client";
import { Layout } from "./components/Layout";
import { ThemeProvider } from "./components/ThemeProvider";
import { ToastProvider } from "./components/Toasts";
import { Loading } from "./components/ui";
import { useAppState, useRallyEvents } from "./hooks/useApp";
import Calendar from "./routes/Calendar";
import CheckIn from "./routes/CheckIn";
import Discover from "./routes/Discover";
import Help from "./routes/Help";
import Home from "./routes/Home";
import Hours from "./routes/Hours";
import OpportunityDetail from "./routes/OpportunityDetail";
import Kiosk from "./routes/org/Kiosk";
import { OrgDashboard } from "./routes/org/OrgDashboard";
import { OrgEventPage, OrgEvents } from "./routes/org/OrgEvents";
import { OrgPersonPage, OrgRoster } from "./routes/org/OrgPeople";
import Settings from "./routes/Settings";
import Setup from "./routes/Setup";
import Sources from "./routes/Sources";

// Reports pulls in the charting library, so it loads on first visit instead of at startup.
const Reports = lazy(() => import("./routes/Reports"));

/** Sends first-time users to the setup wizard. */
function Shell() {
  useRallyEvents();
  const { data, isLoading } = useAppState();
  const location = useLocation();
  const navigate = useNavigate();
  const ready = !!data?.setup_complete;
  // A rallytogether:// link from a kiosk QR code started the app: open its screen once.
  useEffect(() => {
    if (!ready) return;
    void api
      .take_launch_route()
      .then((route) => route && navigate(route))
      .catch(() => undefined);
  }, [ready, navigate]);
  if (isLoading) return <Loading />;
  if (data && !data.setup_complete && location.pathname !== "/setup")
    return <Navigate to="/setup" replace />;
  return (
    <Routes>
      <Route path="/setup" element={<Setup />} />
      <Route element={<Layout />}>
        <Route
          index
          element={data?.mode === "organizer" ? <Navigate to="/org" replace /> : <Home />}
        />
        <Route path="home" element={<Home />} />
        <Route path="discover" element={<Discover />} />
        <Route path="opportunity/:id" element={<OpportunityDetail />} />
        <Route path="calendar" element={<Calendar />} />
        <Route path="hours" element={<Hours />} />
        <Route path="checkin/:id" element={<CheckIn />} />
        <Route path="sources" element={<Sources />} />
        <Route
          path="reports"
          element={
            <Suspense fallback={<Loading />}>
              <Reports />
            </Suspense>
          }
        />
        <Route path="org" element={<OrgDashboard />} />
        <Route path="org/events" element={<OrgEvents />} />
        <Route path="org/events/:id" element={<OrgEventPage />} />
        <Route path="org/roster" element={<OrgRoster />} />
        <Route path="org/roster/:id" element={<OrgPersonPage />} />
        <Route path="org/kiosk" element={<Kiosk />} />
        <Route path="help" element={<Help />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

/** Root: data cache, theme, toasts and hash routing (works when loaded from a file). */
export default function App({ client }: { client?: QueryClient }) {
  const queryClient =
    client ??
    new QueryClient({
      defaultOptions: { queries: { staleTime: 15_000, retry: 1, refetchOnWindowFocus: false } },
    });
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ToastProvider>
          <HashRouter>
            <Shell />
          </HashRouter>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
