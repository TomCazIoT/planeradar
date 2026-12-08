/** Classes de couleur des cartes de chaleur (calendrier et jour × heure). */

import { formatNumber } from "./statistics";

/** Nombre de teintes pour les valeurs non nulles (tokens `--chart-heat-1` à `4`). */
export const HEAT_LEVELS = 4;

export interface HeatScale {
  /** Largeur d'une classe. */
  step: number;
  integer: boolean;
}

/** Classes de largeur égale couvrant ]0, max] ; entières pour des comptages. */
export function heatScale(max: number, integer: boolean): HeatScale {
  const step = max > 0 ? max / HEAT_LEVELS : 1;
  return { step: integer ? Math.max(1, Math.ceil(step)) : step, integer };
}

/** Classe d'une valeur : 0 sans passage, puis 1 à 4. */
export function heatLevel(value: number, scale: HeatScale): number {
  if (value <= 0) return 0;
  return Math.min(HEAT_LEVELS, Math.max(1, Math.ceil(value / scale.step - 1e-9)));
}

/** Libellés de la légende, de « 0 » à la classe la plus forte utilisée. */
export function heatLegend(max: number, scale: HeatScale): string[] {
  const used = max > 0 ? heatLevel(max, scale) : 0;
  const labels = ["0"];
  for (let level = 1; level <= used; level += 1) {
    const upper = scale.step * level;
    if (scale.integer) {
      const lower = scale.step * (level - 1) + 1;
      labels.push(lower === upper ? String(upper) : `${lower} à ${upper}`);
    } else {
      const lower = level === 1 ? "plus de 0" : formatNumber(scale.step * (level - 1));
      labels.push(`${lower} à ${formatNumber(upper)}`);
    }
  }
  return labels;
}
