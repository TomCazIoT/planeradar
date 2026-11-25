import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { fetchPassages, type Passage } from "../api/passages";
import SitesMap from "../components/SitesMap";
import { useSites } from "../hooks/useSites";

export default function SurveillancePage() {
  const { state: sitesState } = useSites();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];
  const [openPassages, setOpenPassages] = useState<Passage[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    fetchPassages({ status: "OPEN" }, controller.signal)
      .then((result) => setOpenPassages(result.results))
      .catch(() => undefined);
    return () => controller.abort();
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
        <SitesMap sites={sites} />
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
