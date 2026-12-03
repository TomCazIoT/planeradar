import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";

import type { TimelineStatistics } from "../api/statistics";
import { displayedData } from "../hooks/useAbortableRequest";
import { useTimelineStatistics } from "../hooks/useStatistics";
import { calendarDays, type CalendarDay } from "../utils/calendar";
import { heatScale } from "../utils/heatmap";
import { formatNumber } from "../utils/statistics";
import HeatGrid from "./HeatGrid";

const ROW_LABELS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"];

function plural(count: number, word: string): string {
  return `${formatNumber(count)} ${word}${count > 1 ? "s" : ""}`;
}

function describe(day: CalendarDay): string {
  if (day.value === null) return `${day.label} : non collecté`;
  return `${day.label} : ${plural(day.value, "passage")}, ${formatNumber(day.collectedHours)} h de collecte`;
}

function CalendarResult({
  data,
  year,
  today,
  onOpenDay,
}: {
  data: TimelineStatistics;
  year: number;
  today: string;
  onOpenDay: (day: string) => void;
}) {
  const [showTable, setShowTable] = useState(false);
  const { days, columns, months } = calendarDays(data.buckets, today);
  const known = days.filter((day) => day.value !== null);
  const total = known.reduce((sum, day) => sum + (day.value ?? 0), 0);
  const max = Math.max(0, ...known.map((day) => day.value ?? 0));
  const scale = heatScale(max, true);
  const latest = days.filter((day) => !day.future).at(-1)?.date;

  return (
    <>
      <p className="muted chart-caption">
        Passages observés en {year} : {formatNumber(total)}, sur {plural(known.length, "jour")} avec
        des données. Un jour partiellement collecté ne compte que les passages observés.
      </p>
      <HeatGrid
        compact
        title={`Calendrier des passages ${year}`}
        legendTitle="Passages par jour"
        rowLabels={ROW_LABELS}
        columnLabels={months}
        columns={columns}
        scale={scale}
        max={max}
        initialKey={latest}
        cells={days.map((day) => ({
          key: day.date,
          row: day.row,
          column: day.column,
          value: day.value,
          future: day.future,
          clickable: day.value !== null,
          description: describe(day),
        }))}
        onCellClick={(cell) => onOpenDay(cell.key)}
      />
      <button
        type="button"
        className="button button--secondary chart-table-toggle"
        aria-expanded={showTable}
        onClick={() => setShowTable((value) => !value)}
      >
        {showTable ? "Masquer les données du calendrier" : "Afficher les données du calendrier"}
      </button>
      {showTable &&
        (known.length === 0 ? (
          <p className="empty-state">Aucune donnée collectée sur cette année.</p>
        ) : (
          <div className="table-wrapper">
            <table className="data-table">
              <caption className="visually-hidden">Passages par jour en {year}</caption>
              <thead>
                <tr>
                  <th scope="col">Jour</th>
                  <th scope="col" className="numeric">
                    Passages
                  </th>
                  <th scope="col" className="numeric">
                    Heures de collecte
                  </th>
                </tr>
              </thead>
              <tbody>
                {known.map((day) => (
                  <tr key={day.date}>
                    <th scope="row">
                      <button
                        type="button"
                        className="link-button"
                        onClick={() => onOpenDay(day.date)}
                      >
                        {day.label}
                      </button>
                    </th>
                    <td className="numeric">{formatNumber(day.value ?? 0)}</td>
                    <td className="numeric">{formatNumber(day.collectedHours)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="field-help">Les jours sans collecte ni passage ne sont pas listés.</p>
          </div>
        ))}
    </>
  );
}

/** Passages par jour sur une année ; un clic sur un jour ouvre son détail. */
export default function YearCalendar({
  siteId,
  today,
  onOpenDay,
}: {
  siteId: number | null;
  today: string;
  onOpenDay: (day: string) => void;
}) {
  const currentYear = Number(today.slice(0, 4));
  const [year, setYear] = useState(currentYear);
  const state = useTimelineStatistics(
    { dateFrom: `${year}-01-01`, dateTo: `${year}-12-31`, siteId },
    "day",
  );
  const data = displayedData(state);

  return (
    <section className="card" aria-labelledby="statistics-calendar-title">
      <div className="card-header">
        <h2 id="statistics-calendar-title">Calendrier des passages</h2>
        <div className="calendar-year">
          <button
            type="button"
            className="button button--secondary period-nav-arrow"
            aria-label="Année précédente"
            onClick={() => setYear(year - 1)}
          >
            <ChevronLeft size={18} aria-hidden />
          </button>
          <span className="tabular" aria-live="polite">
            Année {year}
          </span>
          <button
            type="button"
            className="button button--secondary period-nav-arrow"
            aria-label="Année suivante"
            disabled={year >= currentYear}
            onClick={() => setYear(year + 1)}
          >
            <ChevronRight size={18} aria-hidden />
          </button>
        </div>
      </div>
      {state.status === "error" && (
        <div className="alert alert--error" role="alert">
          <p>{state.message}</p>
        </div>
      )}
      {state.status === "loading" && state.previous === null && (
        <p className="muted">Chargement du calendrier...</p>
      )}
      {data && (
        <div aria-busy={state.status === "loading"} className="statistics-result">
          {/* L'année affichée est celle des données reçues, pas celle demandée. */}
          <CalendarResult
            data={data}
            year={Number(data.buckets[0]?.start.slice(0, 4) ?? year)}
            today={today}
            onOpenDay={onOpenDay}
          />
        </div>
      )}
    </section>
  );
}
