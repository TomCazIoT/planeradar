import { BrowserRouter, Route, Routes } from "react-router-dom";

import AppShell from "./components/AppShell";
import DashboardPage from "./pages/DashboardPage";
import NotFoundPage from "./pages/NotFoundPage";
import ServiceStatusPage from "./pages/ServiceStatusPage";
import PassagesPage from "./pages/PassagesPage";
import PassageDetailPage from "./pages/PassageDetailPage";
import PlaceholderPage from "./pages/PlaceholderPage";
import SitesPage from "./pages/SitesPage";
import SurveillancePage from "./pages/SurveillancePage";

export default function App() {
  return (
    <BrowserRouter>
      <AppShell>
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
