import { useEffect, useRef, useState, type KeyboardEvent } from "react";

import { heatLegend, heatLevel, type HeatScale } from "../utils/heatmap";

export interface HeatCell {
  key: string;
  row: number;
  column: number;
  /** `null` : non collecté ou à venir. */
  value: number | null;
  /** Tranche pas encore commencée : case vide, ce n'est pas une absence de collecte. */
  future?: boolean;
  /** Libellé complet : créneau, valeur et couverture de collecte. */
  description: string;
  clickable?: boolean;
}

interface HeatGridProps {
  /** Nom accessible de la grille. */
  title: string;
  rowLabels: string[];
  /** Libellés placés au-dessus de certaines colonnes. */
  columnLabels: { column: number; label: string }[];
  columns: number;
  cells: HeatCell[];
  scale: HeatScale;
  max: number;
  /** Ce que mesure la légende (ex. « Passages par jour »). */
  legendTitle: string;
  /** Case qui reçoit le focus clavier à l'arrivée sur la grille. */
  initialKey?: string;
  onCellClick?: (cell: HeatCell) => void;
  /** `compact` : cases carrées de taille fixe (calendrier). */
  compact?: boolean;
}

const MOVES: Record<string, [number, number]> = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
};

function cellClass(cell: HeatCell, scale: HeatScale, clickable: boolean): string {
  const state = cell.future
    ? "future"
    : cell.value === null
      ? "uncollected"
      : String(heatLevel(cell.value, scale));
  return `heat-cell heat-cell--${state}${clickable ? " heat-cell--link" : ""}`;
}

/** Grille colorée par intensité, parcourue au clavier avec les flèches. */
export default function HeatGrid({
  title,
  rowLabels,
  columnLabels,
  columns,
  cells,
  scale,
  max,
  legendTitle,
  initialKey,
  onCellClick,
  compact = false,
}: HeatGridProps) {
  const refs = useRef(new Map<string, HTMLButtonElement>());
  const [active, setActive] = useState<string | null>(null);
  const [shown, setShown] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // Sur écran étroit, la grille défile : on part de la case la plus utile.
  useEffect(() => {
    const container = scrollRef.current;
    const cell = initialKey ? refs.current.get(initialKey) : undefined;
    if (!container || !cell) return;
    const overflow = cell.getBoundingClientRect().right - container.getBoundingClientRect().right;
    if (overflow > 0) container.scrollLeft += overflow + 8;
  }, [initialKey]);

  const selectable = cells.filter((cell) => !cell.future);
  const tabKey =
    selectable.find((cell) => cell.key === (active ?? initialKey))?.key ?? selectable[0]?.key;
  const shownCell = cells.find((cell) => cell.key === shown);
  const opens = (cell: HeatCell) => Boolean(onCellClick) && cell.clickable === true;

  function move(event: KeyboardEvent, from: HeatCell) {
    const delta = MOVES[event.key];
    if (!delta) return;
    event.preventDefault();
    // La première case d'une année peut ne pas être un lundi : on saute les trous.
    let row = from.row + delta[0];
    let column = from.column + delta[1];
    while (row >= 0 && row < rowLabels.length && column >= 0 && column < columns) {
      const target = selectable.find((cell) => cell.row === row && cell.column === column);
      if (target) {
        refs.current.get(target.key)?.focus();
        return;
      }
      row += delta[0];
      column += delta[1];
    }
  }

  return (
    <div className={compact ? "heat heat--compact" : "heat"}>
      <ul className="chart-legend" aria-label={`Légende : ${legendTitle}`}>
        <li>{legendTitle} :</li>
        {heatLegend(max, scale).map((label, level) => (
          <li key={label}>
            <span className={`chart-swatch heat-cell--${level}`} aria-hidden />
            {label}
          </li>
        ))}
        <li>
          <span className="chart-swatch chart-swatch--uncollected" aria-hidden />
          Non collecté
        </li>
      </ul>

      <div className="chart-scroll" ref={scrollRef}>
        <div
          className="heat-grid"
          role="group"
          aria-label={title}
          style={{ gridTemplateColumns: `auto repeat(${columns}, var(--heat-column))` }}
          onMouseLeave={() => setShown(null)}
        >
          {columnLabels.map(({ column, label }) => (
            <span
              key={column}
              className="heat-column-label"
              style={{ gridRow: 1, gridColumn: column + 2 }}
              aria-hidden
            >
              {label}
            </span>
          ))}
          {rowLabels.map((label, row) => (
            <span
              key={label}
              className="heat-row-label"
              style={{ gridRow: row + 2, gridColumn: 1 }}
              aria-hidden
            >
              {label}
            </span>
          ))}
          {cells.map((cell) => {
            const position = { gridRow: cell.row + 2, gridColumn: cell.column + 2 };
            if (cell.future) {
              return (
                <span
                  key={cell.key}
                  className={cellClass(cell, scale, false)}
                  style={position}
                  aria-hidden
                />
              );
            }
            return (
              <button
                key={cell.key}
                type="button"
                ref={(element) => {
                  if (element) refs.current.set(cell.key, element);
                  else refs.current.delete(cell.key);
                }}
                className={cellClass(cell, scale, opens(cell))}
                style={position}
                tabIndex={cell.key === tabKey ? 0 : -1}
                aria-label={cell.description}
                aria-disabled={onCellClick && !opens(cell) ? true : undefined}
                onMouseEnter={() => setShown(cell.key)}
                onFocus={() => {
                  setActive(cell.key);
                  setShown(cell.key);
                }}
                onKeyDown={(event) => move(event, cell)}
                onClick={() => {
                  setShown(cell.key);
                  if (opens(cell)) onCellClick?.(cell);
                }}
              />
            );
          })}
        </div>
      </div>

      <p className="heat-readout" aria-hidden>
        {shownCell?.description ?? "Survolez ou sélectionnez une case pour lire sa valeur."}
      </p>
    </div>
  );
}
