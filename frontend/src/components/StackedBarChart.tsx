import { useEffect, useId, useRef, useState } from "react";

import { labelStep, niceScale, roundedTopRectPath, scaleTicks } from "../utils/chart";
import { formatNumber } from "../utils/statistics";

export interface ChartSeries {
  key: string;
  label: string;
  color: string;
}

export interface ChartBar {
  key: string;
  /** Libellé court, sous l'axe. */
  label: string;
  /** Libellé complet, dans l'info-bulle et le tableau. */
  detailLabel: string;
  values: Record<string, number>;
  /** `null` : aucune donnée collectée pour cette tranche. */
  total: number | null;
  /** Tranche pas encore commencée : rien n'est dessiné, ce n'est pas une absence de collecte. */
  future?: boolean;
  /** `false` : rien à ouvrir pour cette tranche, même si le graphique est cliquable. */
  clickable?: boolean;
  /** Précision affichée avec la valeur (ex. couverture de collecte). */
  note?: string;
}

interface StackedBarChartProps {
  /** Nom accessible du graphique. */
  title: string;
  series: ChartSeries[];
  bars: ChartBar[];
  /** En-tête de la colonne de total (ex. « Passages », « Moyenne »). */
  valueLabel: string;
  /** En-tête de la colonne de tranche dans le tableau. */
  bucketLabel: string;
  /** Graduations entières (données de comptage). */
  integer?: boolean;
  /** Clic sur une tranche (ex. afficher son détail). */
  onBarClick?: (index: number) => void;
  /** Invitation affichée dans l'info-bulle quand le clic est possible. */
  clickHint?: string;
}

const HEIGHT = 240;
const MARGIN = { top: 12, right: 8, bottom: 28, left: 40 };
const MIN_SLOT_WIDTH = 8;
const MAX_BAR_WIDTH = 40;
const SEGMENT_GAP = 2;
const BAR_RADIUS = 4;
const DEFAULT_WIDTH = 640;

/** Largeur disponible du conteneur, suivie au redimensionnement. */
function useContainerWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(DEFAULT_WIDTH);

  useEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry.contentRect.width > 0) setWidth(entry.contentRect.width);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  return [ref, width] as const;
}

export default function StackedBarChart({
  title,
  series,
  bars,
  valueLabel,
  bucketLabel,
  integer = false,
  onBarClick,
  clickHint,
}: StackedBarChartProps) {
  const hatchId = `hatch-${useId().replace(/:/g, "")}`;
  const [containerRef, containerWidth] = useContainerWidth();
  const [hovered, setHovered] = useState<number | null>(null);
  const [showTable, setShowTable] = useState(false);

  const visibleSeries = series.filter((item) =>
    bars.some((bar) => (bar.values[item.key] ?? 0) > 0),
  );
  const hasUncollected = bars.some((bar) => bar.total === null && !bar.future);
  const opens = (bar: ChartBar) => Boolean(onBarClick) && !bar.future && bar.clickable !== false;
  const status = (bar: ChartBar) => (bar.future ? "À venir" : "Non collecté");
  const maxTotal = Math.max(0, ...bars.map((bar) => bar.total ?? 0));
  const scale = niceScale(maxTotal, 4, integer);

  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const plotWidth = Math.max(
    containerWidth - MARGIN.left - MARGIN.right,
    bars.length * MIN_SLOT_WIDTH,
  );
  const svgWidth = plotWidth + MARGIN.left + MARGIN.right;
  const slotWidth = plotWidth / Math.max(1, bars.length);
  const barWidth = Math.max(2, Math.min(slotWidth * 0.7, MAX_BAR_WIDTH));
  const step = labelStep(bars.length, plotWidth);
  const y = (value: number) => MARGIN.top + plotHeight * (1 - value / scale.max);
  const slotCenter = (index: number) => MARGIN.left + slotWidth * (index + 0.5);

  const hoveredBar = hovered === null ? null : bars[hovered];
  const summary = `${title} : ${bars.length} tranches, maximum ${formatNumber(maxTotal)}.`;

  return (
    <div className="chart">
      {(visibleSeries.length > 0 || hasUncollected) && (
        <ul className="chart-legend" aria-label="Légende">
          {visibleSeries.map((item) => (
            <li key={item.key}>
              <span className="chart-swatch" style={{ background: item.color }} aria-hidden />
              {item.label}
            </li>
          ))}
          {hasUncollected && (
            <li>
              <span className="chart-swatch chart-swatch--uncollected" aria-hidden />
              Non collecté
            </li>
          )}
        </ul>
      )}

      <div className="chart-scroll" ref={containerRef}>
        <div className="chart-canvas" style={{ width: svgWidth }}>
          <svg
            width={svgWidth}
            height={HEIGHT}
            role="img"
            aria-label={summary}
            onMouseLeave={() => setHovered(null)}
          >
            <defs>
              <pattern
                id={hatchId}
                width="6"
                height="6"
                patternUnits="userSpaceOnUse"
                patternTransform="rotate(45)"
              >
                <rect width="6" height="6" className="chart-uncollected-bg" />
                <line x1="0" y1="0" x2="0" y2="6" className="chart-uncollected-line" />
              </pattern>
            </defs>

            {scaleTicks(scale).map((tick) => (
              <g key={tick}>
                <line
                  x1={MARGIN.left}
                  x2={svgWidth - MARGIN.right}
                  y1={y(tick)}
                  y2={y(tick)}
                  className={tick === 0 ? "chart-baseline" : "chart-grid"}
                />
                <text x={MARGIN.left - 6} y={y(tick)} className="chart-axis-label" textAnchor="end">
                  {formatNumber(tick)}
                </text>
              </g>
            ))}

            {bars.map((bar, index) => {
              const x = slotCenter(index) - barWidth / 2;
              let cumulative = 0;
              const segments = visibleSeries.filter((item) => (bar.values[item.key] ?? 0) > 0);
              return (
                <g key={bar.key} data-testid="chart-bar">
                  {hovered === index && (
                    <rect
                      x={MARGIN.left + slotWidth * index}
                      y={MARGIN.top}
                      width={slotWidth}
                      height={plotHeight}
                      className="chart-hover"
                    />
                  )}
                  {bar.future ? null : bar.total === null ? (
                    <rect
                      x={x}
                      y={MARGIN.top}
                      width={barWidth}
                      height={plotHeight}
                      fill={`url(#${hatchId})`}
                      data-testid="chart-bar-uncollected"
                    />
                  ) : (
                    segments.map((item, segmentIndex) => {
                      const value = bar.values[item.key] ?? 0;
                      const top = y(cumulative + value);
                      const gap = segmentIndex > 0 ? SEGMENT_GAP : 0;
                      const height = Math.max(0, y(cumulative) - top - gap);
                      cumulative += value;
                      return segmentIndex === segments.length - 1 ? (
                        <path
                          key={item.key}
                          d={roundedTopRectPath(x, top, barWidth, height, BAR_RADIUS)}
                          style={{ fill: item.color }}
                        />
                      ) : (
                        <rect
                          key={item.key}
                          x={x}
                          y={top}
                          width={barWidth}
                          height={height}
                          style={{ fill: item.color }}
                        />
                      );
                    })
                  )}
                  {index % step === 0 && (
                    <text
                      x={slotCenter(index)}
                      y={HEIGHT - 8}
                      className="chart-axis-label"
                      textAnchor="middle"
                    >
                      {bar.label}
                    </text>
                  )}
                  <rect
                    x={MARGIN.left + slotWidth * index}
                    y={MARGIN.top}
                    width={slotWidth}
                    height={plotHeight}
                    fill="transparent"
                    className={opens(bar) ? "chart-hit chart-hit--link" : "chart-hit"}
                    onMouseEnter={() => setHovered(index)}
                    onClick={opens(bar) ? () => onBarClick?.(index) : undefined}
                  />
                </g>
              );
            })}
          </svg>

          {hoveredBar && hovered !== null && (
            <div
              className="chart-tooltip"
              style={{
                left: Math.min(Math.max(slotCenter(hovered), 90), svgWidth - 90),
              }}
              aria-hidden
            >
              <strong>{hoveredBar.detailLabel}</strong>
              {hoveredBar.total === null ? (
                <span className="muted">{status(hoveredBar)}</span>
              ) : (
                <>
                  {visibleSeries
                    .filter((item) => (hoveredBar.values[item.key] ?? 0) > 0)
                    .map((item) => (
                      <span key={item.key} className="chart-tooltip-row">
                        <span
                          className="chart-swatch"
                          style={{ background: item.color }}
                          aria-hidden
                        />
                        {item.label}
                        <span className="tabular">
                          {formatNumber(hoveredBar.values[item.key] ?? 0)}
                        </span>
                      </span>
                    ))}
                  <span className="chart-tooltip-row chart-tooltip-total">
                    {valueLabel}
                    <span className="tabular">{formatNumber(hoveredBar.total)}</span>
                  </span>
                </>
              )}
              {hoveredBar.note && !hoveredBar.future && (
                <span className="muted">{hoveredBar.note}</span>
              )}
              {clickHint && opens(hoveredBar) && (
                <span className="chart-tooltip-hint">{clickHint}</span>
              )}
            </div>
          )}
        </div>
      </div>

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
            <caption className="visually-hidden">{title}</caption>
            <thead>
              <tr>
                <th scope="col">{bucketLabel}</th>
                {visibleSeries.map((item) => (
                  <th key={item.key} scope="col" className="numeric">
                    {item.label}
                  </th>
                ))}
                <th scope="col" className="numeric">
                  {valueLabel}
                </th>
                <th scope="col">Collecte</th>
              </tr>
            </thead>
            <tbody>
              {bars.map((bar, index) => (
                <tr key={bar.key}>
                  <th scope="row">
                    {opens(bar) ? (
                      <button
                        type="button"
                        className="link-button"
                        title={clickHint}
                        onClick={() => onBarClick?.(index)}
                      >
                        {bar.detailLabel}
                      </button>
                    ) : (
                      bar.detailLabel
                    )}
                  </th>
                  {visibleSeries.map((item) => (
                    <td key={item.key} className="numeric">
                      {bar.total === null ? "—" : formatNumber(bar.values[item.key] ?? 0)}
                    </td>
                  ))}
                  <td className="numeric">{bar.total === null ? "—" : formatNumber(bar.total)}</td>
                  <td className="muted">{bar.total === null ? status(bar) : bar.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
