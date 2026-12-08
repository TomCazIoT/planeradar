import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { fetchPassagePage, type Passage, type PassageFilters } from "../api/passages";
import AircraftLink from "../components/AircraftLink";
import ChoiceGroup from "../components/ChoiceGroup";
import Pagination from "../components/Pagination";
import PassageTracksView from "../components/PassageTracksView";
import StatusBadge from "../components/StatusBadge";
import { displayedData, useAbortableRequest } from "../hooks/useAbortableRequest";
import { useSites } from "../hooks/useSites";
import { formatDateTime, formatDuration } from "../utils/format";

const PAGE_SIZE = 25;
/** Délai avant d'interroger l'API après une frappe dans un champ texte. */
const TEXT_FILTER_DELAY_MS = 400;

const STATUS: Record<
  Passage["status"],
  { label: string; tone: "positive" | "warning" | "neutral" }
> = {
  OPEN: { label: "En cours", tone: "positive" },
  CLOSED: { label: "Clôturé", tone: "neutral" },
  INTERRUPTED: { label: "Interrompu", tone: "warning" },
};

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

/** Filtres portés par l'URL (ex. depuis les statistiques) ; les valeurs invalides sont ignorées. */
function filtersFromUrl(params: URLSearchParams): PassageFilters {
  const day = (name: string) => {
    const value = params.get(name);
    return value && /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : undefined;
  };
  const integer = (name: string, min: number, max: number) => {
    const raw = params.get(name);
    const value = Number(raw);
    return raw && Number.isInteger(value) && value >= min && value <= max ? value : undefined;
  };
  return {
    date_from: day("date_from"),
    date_to: day("date_to"),
    hour: integer("hour", 0, 23),
    site: integer("site", 1, Number.MAX_SAFE_INTEGER),
  };
}

function PassageListView() {
  const [searchParams] = useSearchParams();
  const { state: sitesState } = useSites();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];

  const [filters, setFilters] = useState<PassageFilters>(() => filtersFromUrl(searchParams));
  const [text, setText] = useState({ icao24: "", callsign: "" });
  const [page, setPage] = useState(1);
  const hasAdvancedFilters = Boolean(
    filters.date_from || filters.date_to || filters.hour !== undefined,
  );
  const [advancedFiltersOpen, setAdvancedFiltersOpen] = useState(hasAdvancedFilters);

  // Les champs texte n'interrogent l'API qu'une fois la frappe terminée.
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setFilters((current) => {
        const icao24 = text.icao24.trim() || undefined;
        const callsign = text.callsign.trim() || undefined;
        if (current.icao24 === icao24 && current.callsign === callsign) return current;
        setPage(1);
        return { ...current, icao24, callsign };
      });
    }, TEXT_FILTER_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [text]);

  function updateFilter(changes: PassageFilters) {
    setFilters((current) => ({ ...current, ...changes }));
    setPage(1);
  }

  const request = useAbortableRequest(
    (signal) => fetchPassagePage(page, PAGE_SIZE, signal, filters),
    JSON.stringify([filters, page]),
  );
  const data = displayedData(request);
  const pageCount = data ? Math.max(1, Math.ceil(data.count / PAGE_SIZE)) : 1;

  return (
    <>
      <section className="card passage-filters" aria-label="Filtres des passages">
        <div className="passage-filter-row">
          <div className="field">
            <label htmlFor="filter-site">Site</label>
            <select
              id="filter-site"
              value={filters.site ?? ""}
              onChange={(event) =>
                updateFilter({ site: event.target.value ? Number(event.target.value) : undefined })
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
              onChange={(event) => updateFilter({ status: event.target.value || undefined })}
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
              value={text.icao24}
              maxLength={6}
              onChange={(event) =>
                setText((current) => ({ ...current, icao24: event.target.value }))
              }
              placeholder="3c6444"
            />
          </div>
          <div className="field">
            <label htmlFor="filter-callsign">Indicatif</label>
            <input
              id="filter-callsign"
              type="text"
              value={text.callsign}
              maxLength={8}
              onChange={(event) =>
                setText((current) => ({ ...current, callsign: event.target.value }))
              }
              placeholder="DLH123"
            />
          </div>
        </div>

        <details
          className="passage-filter-advanced"
          open={advancedFiltersOpen}
          onToggle={(event) => setAdvancedFiltersOpen(event.currentTarget.open)}
        >
          <summary>Plus de filtres</summary>
          <div className="passage-filter-advanced-grid">
            <div className="field">
              <label htmlFor="filter-from">Du</label>
              <input
                id="filter-from"
                type="date"
                value={filters.date_from ?? ""}
                onChange={(event) => updateFilter({ date_from: event.target.value || undefined })}
              />
            </div>
            <div className="field">
              <label htmlFor="filter-to">Au</label>
              <input
                id="filter-to"
                type="date"
                value={filters.date_to ?? ""}
                onChange={(event) => updateFilter({ date_to: event.target.value || undefined })}
              />
            </div>
            <div className="field">
              <label htmlFor="filter-hour">Heure de début</label>
              <select
                id="filter-hour"
                value={filters.hour ?? ""}
                onChange={(event) =>
                  updateFilter({
                    hour: event.target.value === "" ? undefined : Number(event.target.value),
                  })
                }
              >
                <option value="">Toutes</option>
                {Array.from({ length: 24 }, (_, hour) => (
                  <option key={hour} value={hour}>
                    {hour} h – {hour + 1} h
                  </option>
                ))}
              </select>
            </div>
          </div>
        </details>
      </section>

      <section className="card" aria-labelledby="journal-title">
        <div className="card-header">
          <h2 id="journal-title">Passages</h2>
          {data && (
            <span className="muted tabular">
              {data.count} passage{data.count > 1 ? "s" : ""}
            </span>
          )}
        </div>

        {request.status === "error" && (
          <div className="alert alert--error" role="alert">
            <p>{request.message}</p>
          </div>
        )}
        {request.status === "loading" && data === null && <p className="muted">Chargement...</p>}
        {data && data.results.length === 0 && request.status !== "error" && (
          <p className="empty-state">Aucun passage ne correspond à ces critères.</p>
        )}

        {data && data.results.length > 0 && (
          <>
            <div className="table-wrapper">
              <table
                className="data-table"
                aria-labelledby="journal-title"
                aria-busy={request.status === "loading"}
              >
                <thead>
                  <tr>
                    <th scope="col">Site</th>
                    <th scope="col">Aéronef</th>
                    <th scope="col">Début</th>
                    <th scope="col">Fin</th>
                    <th scope="col" className="numeric">
                      Durée
                    </th>
                    <th scope="col" className="numeric">
                      Distance min.
                    </th>
                    <th scope="col">Statut</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((passage) => (
                    <tr key={passage.id}>
                      <td>{passage.site_name}</td>
                      <td>
                        <Link to={`/passages/${passage.id}`} className="row-link">
                          {passage.callsign || passage.icao24}
                        </Link>
                        <AircraftLink icao24={passage.icao24}>
                          {passage.callsign ? passage.icao24 : "Fiche aéronef"}
                        </AircraftLink>
                      </td>
                      <td className="tabular nowrap">
                        {formatDateTime(passage.started_at)}
                        {passage.entry_time_estimated && (
                          <span className="cell-secondary">Estimée</span>
                        )}
                      </td>
                      <td className="tabular nowrap">
                        {passage.ended_at ? formatDateTime(passage.ended_at) : "—"}
                        {passage.status === "INTERRUPTED" && (
                          <span className="cell-secondary">Dernière observation</span>
                        )}
                        {passage.exit_time_estimated && (
                          <span className="cell-secondary">Estimée</span>
                        )}
                      </td>
                      <td className="numeric">{formatDuration(passage.duration_seconds)}</td>
                      <td className="numeric">
                        {passage.min_distance_m !== null
                          ? `${Math.round(passage.min_distance_m).toLocaleString("fr-FR")} m`
                          : "—"}
                      </td>
                      <td>
                        <StatusBadge tone={STATUS[passage.status].tone}>
                          {STATUS[passage.status].label}
                        </StatusBadge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              pageCount={pageCount}
              onPageChange={setPage}
              label="Pagination du journal"
              disabled={request.status === "loading"}
            />
          </>
        )}
      </section>
    </>
  );
}
