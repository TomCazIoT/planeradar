import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { fetchPassages, type Passage, type PassageFilters } from "../api/passages";
import ChoiceGroup from "../components/ChoiceGroup";
import PassageTracksView from "../components/PassageTracksView";
import { useSites } from "../hooks/useSites";

const STATUS_LABELS: Record<Passage["status"], string> = {
  OPEN: "En cours",
  CLOSED: "Clôturé",
  INTERRUPTED: "Interrompu",
};

function formatDuration(seconds: number | null): string {
  if (seconds === null) return "—";
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return minutes > 0 ? `${minutes} min ${rest} s` : `${rest} s`;
}

function formatDateTime(value: string): string {
  return new Date(value).toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

type JournalView = "liste" | "carte";

const JOURNAL_VIEWS: { value: JournalView; label: string }[] = [
  { value: "liste", label: "Liste" },
  { value: "carte", label: "Carte" },
];

export default function PassagesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const view: JournalView = searchParams.get("vue") === "carte" ? "carte" : "liste";

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Journal des passages</h1>
          <p className="page-subtitle">
            Historique des aéronefs détectés dans vos zones de surveillance.
          </p>
        </div>
        <ChoiceGroup
          label="Affichage du journal"
          options={JOURNAL_VIEWS}
          value={view}
          onChange={(next) => setSearchParams(next === "carte" ? { vue: "carte" } : {})}
        />
      </header>
      {view === "carte" ? <PassageTracksView /> : <PassageListView />}
    </>
  );
}

function PassageListView() {
  const { state: sitesState } = useSites();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];

  const [filters, setFilters] = useState<PassageFilters>({});
  const [passages, setPassages] = useState<Passage[]>([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    fetchPassages(filters, controller.signal)
      .then((result) => {
        setPassages(result.results);
        setCount(result.count);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Chargement impossible.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [filters]);

  return (
    <>
      <section className="card">
        <div className="form-grid">
          <div className="field">
            <label htmlFor="filter-site">Site</label>
            <select
              id="filter-site"
              value={filters.site ?? ""}
              onChange={(event) =>
                setFilters((prev) => ({
                  ...prev,
                  site: event.target.value ? Number(event.target.value) : undefined,
                }))
              }
            >
              <option value="">Tous</option>
              {sites.map((site) => (
                <option key={site.id} value={site.id}>
                  {site.name}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="filter-status">Statut</label>
            <select
              id="filter-status"
              value={filters.status ?? ""}
              onChange={(event) =>
                setFilters((prev) => ({ ...prev, status: event.target.value || undefined }))
              }
            >
              <option value="">Tous</option>
              <option value="OPEN">En cours</option>
              <option value="CLOSED">Clôturés</option>
              <option value="INTERRUPTED">Interrompus</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="filter-icao">ICAO24</label>
            <input
              id="filter-icao"
              type="text"
              value={filters.icao24 ?? ""}
              onChange={(event) =>
                setFilters((prev) => ({ ...prev, icao24: event.target.value || undefined }))
              }
              placeholder="3c6444"
            />
          </div>
          <div className="field">
            <label htmlFor="filter-callsign">Indicatif</label>
            <input
              id="filter-callsign"
              type="text"
              value={filters.callsign ?? ""}
              onChange={(event) =>
                setFilters((prev) => ({ ...prev, callsign: event.target.value || undefined }))
              }
              placeholder="DLH123"
            />
          </div>
          <div className="field">
            <label htmlFor="filter-from">Du</label>
            <input
              id="filter-from"
              type="date"
              value={filters.date_from ?? ""}
              onChange={(event) =>
                setFilters((prev) => ({ ...prev, date_from: event.target.value || undefined }))
              }
            />
          </div>
          <div className="field">
            <label htmlFor="filter-to">Au</label>
            <input
              id="filter-to"
              type="date"
              value={filters.date_to ?? ""}
              onChange={(event) =>
                setFilters((prev) => ({ ...prev, date_to: event.target.value || undefined }))
              }
            />
          </div>
        </div>
      </section>

      <section className="card">
        <div className="card-header">
          <h2>Passages</h2>
          <span className="muted">{count} résultat(s)</span>
        </div>

        {loading && <p className="muted">Chargement...</p>}
        {error && (
          <div className="alert alert--error" role="alert">
            <p>{error}</p>
          </div>
        )}

        {!loading && !error && passages.length === 0 && (
          <p className="empty-state">Aucun passage enregistré.</p>
        )}

        {!loading && passages.length > 0 && (
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Site</th>
                  <th>Aéronef</th>
                  <th>Début</th>
                  <th>Fin</th>
                  <th>Durée</th>
                  <th>Distance min.</th>
                  <th>Statut</th>
                </tr>
              </thead>
              <tbody>
                {passages.map((passage) => (
                  <tr key={passage.id}>
                    <td>{passage.site_name}</td>
                    <td>
                      {passage.callsign || passage.icao24}
                      <br />
                      <span className="muted">{passage.icao24}</span>
                    </td>
                    <td>
                      {formatDateTime(passage.started_at)}
                      {passage.entry_time_estimated && (
                        <>
                          <br />
                          <span className="muted">Estimée</span>
                        </>
                      )}
                    </td>
                    <td>
                      {passage.ended_at ? formatDateTime(passage.ended_at) : "—"}
                      {passage.status === "INTERRUPTED" && (
                        <>
                          <br />
                          <span className="muted">Dernière observation</span>
                        </>
                      )}
                      {passage.exit_time_estimated && (
                        <>
                          <br />
                          <span className="muted">Estimée</span>
                        </>
                      )}
                    </td>
                    <td>{formatDuration(passage.duration_seconds)}</td>
                    <td>
                      {passage.min_distance_m !== null
                        ? `${Math.round(passage.min_distance_m)} m`
                        : "—"}
                    </td>
                    <td>
                      <span className={`status-pill status-pill--${passage.status.toLowerCase()}`}>
                        {STATUS_LABELS[passage.status]}
                      </span>
                    </td>
                    <td>
                      <Link to={`/passages/${passage.id}`}>Détail</Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
