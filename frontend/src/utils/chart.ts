/** Utilitaires de géométrie et d'échelle pour les graphiques SVG. */

export interface NiceScale {
  /** Borne haute de l'axe, multiple de `step`. */
  max: number;
  step: number;
}

const NICE_FACTORS = [1, 2, 2.5, 5, 10];

/**
 * Échelle « ronde » de 0 à au moins `maxValue`, avec environ `tickCount` graduations.
 * `integer` impose des graduations entières (données de comptage).
 */
export function niceScale(maxValue: number, tickCount = 4, integer = false): NiceScale {
  if (!Number.isFinite(maxValue) || maxValue <= 0) return { max: 1, step: 1 };
  const rough = maxValue / tickCount;
  const magnitude = 10 ** Math.floor(Math.log10(rough));
  const factor = NICE_FACTORS.find((value) => value * magnitude >= rough) ?? 10;
  let step = Number((factor * magnitude).toPrecision(12));
  if (integer) step = Math.max(1, Math.ceil(step));
  const max = Number((Math.ceil(maxValue / step - 1e-9) * step).toPrecision(12));
  return { max, step };
}

/** Graduations de 0 à `scale.max` incluses. */
export function scaleTicks(scale: NiceScale): number[] {
  const count = Math.round(scale.max / scale.step);
  return Array.from({ length: count + 1 }, (_, index) =>
    Number((index * scale.step).toPrecision(12)),
  );
}

/** Rectangle aux coins supérieurs arrondis (extrémité de donnée d'une barre). */
export function roundedTopRectPath(
  x: number,
  y: number,
  width: number,
  height: number,
  radius: number,
): string {
  const r = Math.max(0, Math.min(radius, width / 2, height));
  return [
    `M${x},${y + height}`,
    `V${y + r}`,
    `Q${x},${y} ${x + r},${y}`,
    `H${x + width - r}`,
    `Q${x + width},${y} ${x + width},${y + r}`,
    `V${y + height}`,
    "Z",
  ].join(" ");
}

/** Pas d'affichage des étiquettes pour ne pas les superposer. */
export function labelStep(barCount: number, plotWidth: number, minLabelWidth = 52): number {
  const maxLabels = Math.max(1, Math.floor(plotWidth / minLabelWidth));
  return Math.max(1, Math.ceil(barCount / maxLabels));
}
