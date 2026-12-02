/** Découpage des trajectoires pour l'affichage cartographique. */

import type { TrackPointData } from "../api/tracks";

export type LatLng = [number, number];

export interface TrackSegment {
  points: LatLng[];
  /** Au moins une extrémité est une position estimée : tracé en pointillés. */
  estimated: boolean;
}

/**
 * Regroupe les points en segments continus de même nature : un tronçon touchant
 * une position interpolée est « estimé », les autres sont mesurés.
 */
export function splitTrack(points: TrackPointData[]): TrackSegment[] {
  const segments: TrackSegment[] = [];
  for (let index = 1; index < points.length; index += 1) {
    const from = points[index - 1];
    const to = points[index];
    const estimated = from.interpolated || to.interpolated;
    const last = segments[segments.length - 1];
    const end: LatLng = [to.latitude, to.longitude];
    if (last && last.estimated === estimated) {
      last.points.push(end);
    } else {
      segments.push({ estimated, points: [[from.latitude, from.longitude], end] });
    }
  }
  return segments;
}

export interface TrackStyle {
  weight: number;
  opacity: number;
}

/**
 * Épaisseur et opacité des tracés selon leur nombre : opaques quand ils sont
 * peu nombreux, transparents quand ils se superposent par milliers, pour que
 * les couloirs fréquentés ressortent sans masquer la carte.
 */
export function densityStyle(trackCount: number): TrackStyle {
  const opacity = Math.min(0.85, Math.max(0.12, 6 / Math.sqrt(Math.max(1, trackCount))));
  const weight = trackCount > 500 ? 1.5 : trackCount > 100 ? 2 : 3;
  return { weight, opacity: Number(opacity.toFixed(2)) };
}
