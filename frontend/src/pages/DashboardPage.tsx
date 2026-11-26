import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { fetchPassages, fetchPassagePositions, type Passage } from "../api/passages";
import type { AircraftMarkerData } from "../components/SitesMap";
import SitesMap from "../components/SitesMap";
import StatusBadge from "../components/StatusBadge";
import { useSites } from "../hooks/useSites";

export default function DashboardPage() {
  const navigate = useNavigate();
  const { state: sitesState } = useSites();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];
  const [passages, setPassages] = useState<Passage[]>([]);
  const [openPassages, setOpenPassages] = useState<Passage[]>([]);
  const [aircraft, setAircraft] = useState<AircraftMarkerData[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    fetchPassages({}, controller.signal)
      .then((result) => setPassages(result.results.slice(0, 5)))
      .catch(() => undefined);
    return () => controller.abort();
  }, []);

  useEffect(() => {
    let cancelled = false;

    const load = async () => {
      try {
        const result = await fetchPassages({ status: "OPEN" });
        if (cancelled) return;
        setOpenPassages(result.results);
        const positions = await Promise.allSettled(
          result.results.map(async (passage) => {
            const passagePositions = await fetchPassagePositions(passage.id);
            const last = passagePositions[passagePositions.length - 1];
            if (!last) return null;
            const marker: AircraftMarkerData = {
              id: passage.id,
              latitude: last.latitude,
              longitude: last.longitude,
              label: passage.callsign || passage.icao24,
              heading: last.heading_deg,
            };
            return marker;
          }),
        );
        if (cancelled) return;
        setAircraft(
          positions
            .filter((entry): entry is PromiseFulfilledResult<AircraftMarkerData | null> => entry.status === "fulfilled")
            .map((entry) => entry.value)
            .filter((value): value is AircraftMarkerData => value !== null),
        );
      } catch {
        // Ignorer les erreurs transitoires.
      }
    };

    void load();
    const timer = window.setInterval(() => void load(), 30000);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  const STATUS_LABELS: Record<Passage["status"], string> = {
    OPEN: "En cours",
    CLOSED: "Clôturé",
    INTERRUPTED: "Interrompu",
  };

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Tableau de bord</h1>
          <p className="page-subtitle">Vue d'ensemble de votre surveillance du ciel.</p>
        </div>
      </header>

      <section className="card" aria-labelledby="surveillance-map-title">
        <div className="card-header">
          <h2 id="surveillance-map-title">Carte de surveillance</h2>
        </div>
        <SitesMap
          sites={sites}
          aircraft={aircraft}
          passages={openPassages}
          onAircraftClick={(id) => navigate(`/passages/${id}`)}
        />
      </section>

      <section className="card" aria-labelledby="latest-passages-title">
        <div className="card-header">
          <h2 id="latest-passages-title">Derniers passages</h2>
          <span className="muted">{passages.length}</span>
        </div>
        {passages.length === 0 ? (
          <p className="empty-state">Aucun passage enregistré pour le moment.</p>
        ) : (
          <ul className="site-list">
            {passages.map((passage) => (
              <li key={passage.id} className="site-card">
                <div className="site-card-header">
                  <h3>{passage.callsign || passage.icao24}</h3>
                  <StatusBadge tone={passage.status === "OPEN" ? "positive" : "neutral"}>
                    {STATUS_LABELS[passage.status]}
                  </StatusBadge>
                </div>
                <p className="site-address">{passage.site_name}</p>
                <p className="card-meta">{new Date(passage.started_at).toLocaleString("fr-FR")}</p>
                <Link to={`/passages/${passage.id}`} className="button button--secondary">
                  Détail
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card" aria-labelledby="sites-summary-title">
        <div className="card-header">
          <h2 id="sites-summary-title">Sites actifs</h2>
          <span className="muted">{sites.filter((s) => s.is_active).length}</span>
        </div>
        {sites.length === 0 ? (
          <p className="empty-state">Aucun site configuré.</p>
        ) : (
          <p className="card-meta">
            {sites.filter((s) => s.is_active).length} site(s) actif(s) sur {sites.length}.
          </p>
        )}
      </section>
    </>
  );
}
