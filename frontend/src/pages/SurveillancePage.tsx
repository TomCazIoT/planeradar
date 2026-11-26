import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { fetchPassages, fetchPassagePositions, type Passage } from "../api/passages";
import type { AircraftMarkerData } from "../components/SitesMap";
import SitesMap from "../components/SitesMap";
import { useSites } from "../hooks/useSites";

export default function SurveillancePage() {
  const navigate = useNavigate();
  const { state: sitesState } = useSites();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];
  const [openPassages, setOpenPassages] = useState<Passage[]>([]);
  const [aircraft, setAircraft] = useState<AircraftMarkerData[]>([]);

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

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Surveillance</h1>
          <p className="page-subtitle">Carte des sites et aéronefs actuellement détectés.</p>
        </div>
      </header>

      <section className="card" aria-labelledby="surveillance-map-title">
        <div className="card-header">
          <h2 id="surveillance-map-title">Carte</h2>
        </div>
        <SitesMap
          sites={sites}
          aircraft={aircraft}
          passages={openPassages}
          onAircraftClick={(id) => navigate(`/passages/${id}`)}
        />
      </section>

      <section className="card" aria-labelledby="open-passages-title">
        <div className="card-header">
          <h2 id="open-passages-title">Passages en cours</h2>
          <span className="muted">{openPassages.length}</span>
        </div>
        {openPassages.length === 0 ? (
          <p className="empty-state">Aucun passage en cours.</p>
        ) : (
          <ul className="site-list">
            {openPassages.map((passage) => (
              <li key={passage.id} className="site-card">
                <div className="site-card-header">
                  <span
                    className="aircraft-dot aircraft-pastille"
                    data-testid="aircraft-pastille"
                    aria-label="Avion en cours de passage"
                  />
                  <h3>{passage.callsign || passage.icao24}</h3>
                </div>
                <p className="site-address">{passage.site_name}</p>
                <p className="card-meta">
                  Début : {new Date(passage.started_at).toLocaleString("fr-FR")}
                </p>
                <Link to={`/passages/${passage.id}`} className="button button--secondary">
                  Détail
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}