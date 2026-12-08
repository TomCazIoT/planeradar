import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchAircraft, fetchAircraftPassages, type Aircraft } from "../api/aircraft";
import Pagination from "../components/Pagination";
import PassageTable from "../components/PassageTable";
import { displayedData, useAbortableRequest } from "../hooks/useAbortableRequest";

const PAGE_SIZE = 25;
const MISSING = "Indisponible";

function categoryLabel({ category }: Aircraft): string {
  return category.inferred ? `${category.label} (déduite du code type)` : category.label;
}

function AircraftDetails({ aircraft }: { aircraft: Aircraft }) {
  const rows: [string, string][] = [
    ["ICAO24", aircraft.icao24],
    ["Dernier indicatif", aircraft.callsign || MISSING],
    ["Immatriculation", aircraft.registration || MISSING],
    ["Constructeur", aircraft.manufacturer || MISSING],
    ["Modèle", aircraft.model || MISSING],
    ["Code type", aircraft.aircraft_type || MISSING],
    ["Catégorie", categoryLabel(aircraft)],
  ];
  return (
    <section className="card" aria-label="Caractéristiques">
      <dl className="site-meta aircraft-meta">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function AircraftSheet({ icao24 }: { icao24: string }) {
  const [page, setPage] = useState(1);
  const aircraft = useAbortableRequest(
    (signal) => fetchAircraft(icao24, signal),
    `aircraft-${icao24}`,
  );
  const passages = useAbortableRequest(
    (signal) => fetchAircraftPassages(icao24, page, PAGE_SIZE, signal),
    `aircraft-passages-${icao24}-${page}`,
  );
  const details = displayedData(aircraft);
  const list = displayedData(passages);

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Aéronef {details?.registration || icao24}</h1>
          <p className="page-subtitle">Caractéristiques et passages observés près de vos sites.</p>
        </div>
        <Link to="/passages" className="button button--secondary">
          Journal des passages
        </Link>
      </header>

      {aircraft.status === "error" && (
        <div className="alert alert--error" role="alert">
          <p>{aircraft.message}</p>
        </div>
      )}
      {!details && aircraft.status !== "error" && <p className="muted">Chargement...</p>}
      {details && <AircraftDetails aircraft={details} />}

      {aircraft.status !== "error" && (
        <section className="card" aria-labelledby="aircraft-passages-title">
          <div className="card-header">
            <h2 id="aircraft-passages-title">Passages</h2>
            {list && (
              <span className="muted tabular">
                {list.count} passage{list.count > 1 ? "s" : ""}
              </span>
            )}
          </div>
          {passages.status === "error" && (
            <div className="alert alert--error" role="alert">
              <p>{passages.message}</p>
            </div>
          )}
          {!list && passages.status !== "error" && <p className="muted">Chargement...</p>}
          {list && list.results.length === 0 && (
            <p className="empty-state">Aucun passage enregistré pour cet aéronef.</p>
          )}
          {list && list.results.length > 0 && (
            <>
              <PassageTable
                passages={list.results}
                labelledBy="aircraft-passages-title"
                busy={passages.status === "loading"}
              />
              <Pagination
                page={page}
                pageCount={Math.ceil(list.count / PAGE_SIZE)}
                onPageChange={setPage}
                label="Pagination des passages de l'aéronef"
                disabled={passages.status === "loading"}
              />
            </>
          )}
        </section>
      )}
    </>
  );
}

export default function AircraftPage() {
  const { icao24 = "" } = useParams<{ icao24: string }>();
  if (!/^[0-9a-f]{6}$/i.test(icao24)) {
    return (
      <div className="alert alert--error" role="alert">
        <p>Identifiant ICAO24 invalide.</p>
      </div>
    );
  }
  // Changer d'aéronef repart de la première page.
  return <AircraftSheet key={icao24} icao24={icao24.toLowerCase()} />;
}
