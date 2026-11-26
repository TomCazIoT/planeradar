import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { fetchOpenPassages, type Passage } from "../api/passages";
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
        const result = await fetchOpenPassages();
        if (cancelled) return;
        setOpenPassages(result);
        setAircraft(
          result.flatMap((passage): AircraftMarkerData[] => {
            const position = passage.latest_position;
            return position
              ? [
                  {
                    id: passage.id,
                    latitude: position.latitude,
                    longitude: position.longitude,
                    label: passage.callsign || passage.icao24,
                    heading: position.heading_deg,
                  },
                ]
              : [];
          }),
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
