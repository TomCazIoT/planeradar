/** Couleurs des catégories d'aéronefs, partagées par les graphiques et la carte. */

import type { AircraftCategoryKey, CategoryInfo } from "../api/statistics";

/** Couleurs fixes par catégorie (palette validée, tokens définis dans index.css). */
export const CATEGORY_COLORS: Record<AircraftCategoryKey, string> = {
  jet: "var(--chart-jet)",
  turboprop: "var(--chart-turboprop)",
  piston: "var(--chart-piston)",
  helicopter: "var(--chart-helicopter)",
  other: "var(--chart-other)",
  unknown: "var(--chart-unknown)",
};

export function categoryColor(key: string): string {
  return CATEGORY_COLORS[key as AircraftCategoryKey] ?? CATEGORY_COLORS.unknown;
}

export interface CategorySeries {
  key: string;
  label: string;
  color: string;
}

export function toSeries(categories: CategoryInfo[]): CategorySeries[] {
  return categories.map((category) => ({
    key: category.key,
    label: category.label,
    color: categoryColor(category.key),
  }));
}

/** Gris de secours si un token n'est pas défini (ex. environnement de test). */
const FALLBACK_COLOR = "#9aa5b5";

/**
 * Valeur concrète d'une couleur `var(--token)` : nécessaire pour les rendus qui
 * n'interprètent pas le CSS (canvas Leaflet).
 */
export function resolveCssColor(value: string): string {
  const match = /^var\((--[\w-]+)\)$/.exec(value.trim());
  if (!match) return value;
  if (typeof document === "undefined") return FALLBACK_COLOR;
  const resolved = getComputedStyle(document.documentElement).getPropertyValue(match[1]).trim();
  return resolved || FALLBACK_COLOR;
}
