import { useState } from "react";

import type { HeatmapCell, HeatmapStatistics } from "../api/statistics";
import { heatScale } from "../utils/heatmap";
import { formatNumber, slotLabels } from "../utils/statistics";
import HeatGrid from "./HeatGrid";

const HOURS = Array.from({ length: 24 }, (_, hour) => hour);
const WEEKDAYS = [1, 2, 3, 4, 5, 6, 7];

function averageText(cell: HeatmapCell): string {
  if (cell.average === null) return "Non collecté";
  // Une moyenne arrondie à zéro ne doit pas passer pour une absence de passage.
  if (cell.average === 0 && cell.total > 0) return "< 0,01";
  return formatNumber(cell.average);
}

function describe(cell: HeatmapCell): string {
  const slot = `${slotLabels(cell.weekday, "week")[1]}, ${slotLabels(cell.hour, "day")[1]}`;
  if (cell.average === null) return `${slot} : non collecté`;
  const passages = `${formatNumber(cell.total)} passage${cell.total > 1 ? "s" : ""}`;
  return `${slot} : ${averageText(cell)} par heure (${passages} en ${formatNumber(cell.collected_hours)} h de collecte)`;
}

/** Valeur placée sur l'échelle : positive dès qu'un passage a été observé. */
function level(cell: HeatmapCell): number | null {
  if (cell.average === null) return null;
  return cell.average === 0 && cell.total > 0 ? Number.MIN_VALUE : cell.average;
}

export default function WeekHeatmap({ data }: { data: HeatmapStatistics }) {
  const [showTable, setShowTable] = useState(false);
  if (data.collected_hours === 0) {
    return (
      <p className="empty-state">
        Aucune collecte réussie sur cette période : moyenne indisponible.
      </p>
    );
  }

  const max = Math.max(0, ...data.cells.map((cell) => cell.average ?? 0));
  const bySlot = new Map(data.cells.map((cell) => [`${cell.weekday}-${cell.hour}`, cell]));

  return (
    <>
      <p className="muted chart-caption">
        Nombre moyen de passages par heure, pour chaque jour de la semaine et heure. Calculé sur{" "}
        {formatNumber(data.collected_hours)} h de collecte réussie. Tendance observée, pas une
        prévision ; un créneau peu collecté est peu représentatif.
      </p>
      <HeatGrid
        title="Passages moyens par jour de la semaine et heure"
        legendTitle="Passages par heure"
        rowLabels={WEEKDAYS.map((day) => slotLabels(day, "week")[0])}
        columnLabels={HOURS.filter((hour) => hour % 3 === 0).map((hour) => ({
          column: hour,
          label: `${hour} h`,
        }))}
        columns={HOURS.length}
        scale={heatScale(max, false)}
        max={max}
        cells={data.cells.map((cell) => ({
          key: `${cell.weekday}-${cell.hour}`,
          row: cell.weekday - 1,
          column: cell.hour,
          value: level(cell),
          description: describe(cell),
        }))}
      />
      <button
        type="button"
        className="button button--secondary chart-table-toggle"
        aria-expanded={showTable}
        onClick={() => setShowTable((value) => !value)}
      >
        {showTable ? "Masquer les données" : "Afficher les données"}
      </button>
      {showTable && (
        <div className="table-wrapper">
          <table className="data-table">
            <caption className="visually-hidden">
              Passages moyens par heure, par jour de la semaine
            </caption>
            <thead>
              <tr>
                <th scope="col">Heure</th>
                {WEEKDAYS.map((day) => (
                  <th key={day} scope="col" className="numeric">
                    {slotLabels(day, "week")[1]}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {HOURS.map((hour) => (
                <tr key={hour}>
                  <th scope="row">{slotLabels(hour, "day")[1]}</th>
                  {WEEKDAYS.map((day) => {
                    const cell = bySlot.get(`${day}-${hour}`);
                    return (
                      <td key={day} className="numeric">
                        {cell ? averageText(cell) : "—"}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
