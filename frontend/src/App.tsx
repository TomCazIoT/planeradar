import { lazy, Suspense, useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { fetchSession, logout, type SessionInfo } from "./api/auth";
import AppShell from "./components/AppShell";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import NotFoundPage from "./pages/NotFoundPage";
import ServiceStatusPage from "./pages/ServiceStatusPage";

// Pages chargées à la demande : le premier affichage reste léger.
const ConfigurationPage = lazy(() => import("./pages/ConfigurationPage"));
const PassageDetailPage = lazy(() => import("./pages/PassageDetailPage"));
const PassagesPage = lazy(() => import("./pages/PassagesPage"));
const SitesPage = lazy(() => import("./pages/SitesPage"));
const StatisticsPage = lazy(() => import("./pages/StatisticsPage"));

export default function App() {
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [sessionLoaded, setSessionLoaded] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchSession(controller.signal)
      .then(setSession)
      .catch(() => setSession({ authenticated: false, username: null, csrf_token: "" }))
      .finally(() => {
        if (!controller.signal.aborted) setSessionLoaded(true);
      });
    return () => controller.abort();
  }, []);

  if (!sessionLoaded) {
    return (
      <main className="login-page">
        <p className="muted">Vérification de la session...</p>
      </main>
    );
  }

  if (!session?.authenticated) {
    return (
      <LoginPage
        onAuthenticated={(authenticatedSession) =>
          setSession({ ...authenticatedSession, csrf_token: session?.csrf_token ?? "" })
        }
      />
    );
  }

  async function handleLogout() {
    setLogoutError(null);
    try {
      await logout();
      setSession({ authenticated: false, username: null, csrf_token: "" });
    } catch {
      setLogoutError("Déconnexion impossible. Vérifiez la connexion et réessayez.");
    }
  }

  return (
    <BrowserRouter>
      <AppShell username={session.username ?? ""} onLogout={handleLogout} logoutError={logoutError}>
        <Suspense fallback={<p className="muted">Chargement...</p>}>
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/sites" element={<SitesPage />} />
            <Route path="/passages" element={<PassagesPage />} />
            <Route path="/passages/:id" element={<PassageDetailPage />} />
            <Route path="/statistiques" element={<StatisticsPage />} />
            <Route path="/etat-du-service" element={<ServiceStatusPage />} />
            <Route path="/configuration" element={<ConfigurationPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </Suspense>
      </AppShell>
    </BrowserRouter>
  );
}
