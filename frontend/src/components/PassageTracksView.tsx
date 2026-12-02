import { useState } from "react";

import { fetchSiteTracks, type SiteTracks } from "../api/tracks";
import { displayedData, useAbortableRequest } from "../hooks/useAbortableRequest";
import { useSites } from "../hooks/useSites";
import { CATEGORY_COLORS, categoryColor } from "../utils/categories";
import { periodRange, periodStart, todayIso, type CalendarView } from "../utils/statistics";
import ChoiceGroup from "./ChoiceGroup";
import PeriodNavigator from "./PeriodNavigator";
import TracksMap from "./TracksMap";

const VIEWS: { value: CalendarView; label: string }[] = [
  { value: "day", label: "Jour" },
  { value: "week", label: "Semaine" },
  { value: "month", label: "Mois" },
  { value: "year", label: "Année" },
];

/** Au-delà, les tracés sont affichés en mode densité. */
const DENSE_THRESHOLD = 500;

function plural(count: number, word: string): string {
  return `${count} ${word}${count > 1 ? "s" : ""}`;
}

function TracksLegend({
  data,
  hidden,
  onToggle,
}: {
  data: SiteTracks;
  hidden: Set<string>;
  onToggle: (key: string) => void;
}) {
  const counts = new Map<string, number>();
  for (const track of data.tracks) {
    counts.set(track.category, (counts.get(track.category) ?? 0) + 1);
  }
  const present = data.categories.filter((category) => counts.has(category.key));
  if (present.length === 0) return null;

  return (
    <div className="tracks-legend" role="group" aria-label="Catégories affichées">
      {present.map((category) => {
        const visible = !hidden.has(category.key);
        return (
          <button
            key={category.key}
            type="button"
            className={`chip tracks-legend-item${visible ? "" : " tracks-legend-item--off"}`}
            aria-pressed={visible}
            onClick={() => onToggle(category.key)}
          >
            <span
              className="chart-swatch"
              style={{ background: categoryColor(category.key) }}
              aria-hidden
            />
            {category.label}
            <span className="tabular muted">{counts.get(category.key)}</span>
          </button>
        );
      })}
    </div>
  );
}

/** Vue carte du journal : trajectoires des passages d'un site sur une période. */
export default function PassageTracksView() {
  const { state: sitesState } = useSites();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];
  const defaultSite = sites.find((site) => site.is_active && !site.archived_at) ?? sites[0];

  const [today] = useState(() => todayIso());
  const [chosenSiteId, setChosenSiteId] = useState<number | null>(null);
  const [view, setView] = useState<CalendarView>("week");
  const [anchor, setAnchor] = useState(today);
  const [hidden, setHidden] = useState<Set<string>>(() => new Set());

  const siteId = chosenSiteId ?? defaultSite?.id ?? null;
  const [dateFrom, dateTo] = periodRange(view, anchor);
  const request = useAbortableRequest(
    siteId === null ? null : (signal) => fetchSiteTracks(siteId, dateFrom, dateTo, signal),
    JSON.stringify([siteId, dateFrom, dateTo]),
  );
  const data = displayedData(request);

  // Vue année ou période chargée : traits fins et transparents, sans info-bulle.
  const dense = view === "year" || (data?.tracks.length ?? 0) > DENSE_THRESHOLD;
  const withPoints = data ? data.tracks.filter((track) => track.points.length > 0) : [];
  const visibleTracks = withPoints.filter((track) => !hidden.has(track.category));
  const withoutPoints = data ? data.tracks.length - withPoints.length : 0;
  const categoryLabels = Object.fromEntries(
    (data?.categories ?? []).map((category) => [category.key, category.label]),
  );

  function toggleCategory(key: string) {
    setHidden((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  if (sitesState.status === "error") {
    return (
      <div className="alert alert--error" role="alert">
        <p>Impossible de charger les sites.</p>
      </div>
    );
  }
  if (sitesState.status === "ready" && sites.length === 0) {
    return <p className="empty-state">Ajoutez un site pour afficher les trajectoires.</p>;
  }

  return (
    <section className="card" aria-labelledby="tracks-title">
      <div className="card-header">
        <h2 id="tracks-title">Trajectoires</h2>
        <ChoiceGroup
          label="Période affichée"
          options={VIEWS}
          value={view}
          onChange={(nextView) => {
            setView(nextView);
            setAnchor(periodStart(nextView, anchor));
          }}
        />
      </div>

      <div className="tracks-toolbar">
        <div className="field tracks-site">
          <label htmlFor="tracks-site">Site</label>
          <select
            id="tracks-site"
            value={siteId ?? ""}
            onChange={(event) => setChosenSiteId(Number(event.target.value))}
          >
            {sites.map((site) => (
              <option key={site.id} value={site.id}>
                {site.name}
              </option>
            ))}
          </select>
        </div>
        <PeriodNavigator view={view} anchor={anchor} today={today} onAnchorChange={setAnchor} />
      </div>

      {request.status === "error" && (
        <div className="alert alert--error" role="alert">
          <p>{request.message}</p>
        </div>
      )}
      {request.status === "loading" && data === null && (
        <p className="muted">Chargement des trajectoires...</p>
      )}

      {data && (
        <div aria-busy={request.status === "loading"} className="statistics-result">
          <p className="muted chart-caption">
            {plural(data.passage_count, "passage")}
            {withoutPoints > 0 && ` · ${withoutPoints} sans position exploitable`}. Une position par
            collecte : les tracés sont des lignes brisées ; pointillés : portions estimées.
            {dense &&
              " Vue dense : pas de fiche au clic sur un tracé, passez en vue Mois pour le détail."}
          </p>
          {data.truncated && (
            <p className="alert alert--warning" role="status">
              Seuls les {data.tracks.length} premiers passages sont affichés : choisissez une
              période plus courte.
            </p>
          )}
          <TracksLegend data={data} hidden={hidden} onToggle={toggleCategory} />
          <TracksMap
            site={data.site}
            tracks={visibleTracks}
            categoryLabels={categoryLabels}
            categoryColors={CATEGORY_COLORS}
            dense={dense}
          />
          {data.tracks.length === 0 && (
            <p className="empty-state">Aucun passage sur cette période.</p>
          )}
        </div>
      )}
    </section>
  );
}
