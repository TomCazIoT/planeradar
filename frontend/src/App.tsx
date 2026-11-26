import { useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { fetchSession, logout, type SessionInfo } from "./api/auth";
import AppShell from "./components/AppShell";
import DashboardPage from "./pages/DashboardPage";
import NotFoundPage from "./pages/NotFoundPage";
import ServiceStatusPage from "./pages/ServiceStatusPage";
import PassagesPage from "./pages/PassagesPage";
import PassageDetailPage from "./pages/PassageDetailPage";
import PlaceholderPage from "./pages/PlaceholderPage";
import LoginPage from "./pages/LoginPage";
import SitesPage from "./pages/SitesPage";
import SurveillancePage from "./pages/SurveillancePage";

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
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/sites" element={<SitesPage />} />
          <Route path="/surveillance" element={<SurveillancePage />} />
          <Route path="/passages" element={<PassagesPage />} />
          <Route path="/passages/:id" element={<PassageDetailPage />} />
          <Route path="/etat-du-service" element={<ServiceStatusPage />} />
          <Route
            path="/configuration"
            element={
              <PlaceholderPage
                title="Configuration"
                description="Réglez les paramètres de collecte, de rétention et d'affichage."
              />
            }
          />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </AppShell>
    </BrowserRouter>
  );
}
