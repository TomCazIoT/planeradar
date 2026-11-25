import { BrowserRouter, Route, Routes } from "react-router-dom";

import AppShell from "./components/AppShell";
import DashboardPage from "./pages/DashboardPage";
import NotFoundPage from "./pages/NotFoundPage";
import PlaceholderPage from "./pages/PlaceholderPage";

export default function App() {
  return (
    <BrowserRouter>
      <AppShell>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route
            path="/sites"
            element={
              <PlaceholderPage
                title="Sites"
                description="Créez et gérez les lieux dont vous souhaitez surveiller le ciel."
              />
            }
          />
          <Route
            path="/surveillance"
            element={
              <PlaceholderPage
                title="Surveillance"
                description="La carte des sites, des aéronefs détectés et des trajectoires."
              />
            }
          />
          <Route
            path="/passages"
            element={
              <PlaceholderPage
                title="Journal des passages"
                description="Retrouvez l'historique des aéronefs passés près de vos sites."
              />
            }
          />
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
