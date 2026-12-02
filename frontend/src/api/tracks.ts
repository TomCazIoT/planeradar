import { ApiError, apiGet } from "./client";
import type { AircraftCategoryKey, CategoryInfo } from "./statistics";

export interface TrackPointData {
  latitude: number;
  longitude: number;
  observed_at: string;
  /** Position estimée (entrée ou sortie du rayon), pas mesurée. */
  interpolated: boolean;
}

export interface PassageTrack {
  passage_id: number;
  icao24: string;
  callsign: string;
  category: AircraftCategoryKey;
  status: "OPEN" | "CLOSED" | "INTERRUPTED";
  started_at: string;
  ended_at: string | null;
  /** Points dans l'ordre chronologique ; peut être vide. */
  points: TrackPointData[];
}

export interface SiteTracks {
  site: { id: number; name: string; latitude: number; longitude: number; radius_m: number };
  timezone: string;
  categories: CategoryInfo[];
  /** Nombre total de passages de la période. */
  passage_count: number;
  /** Vrai si seuls les premiers passages sont renvoyés. */
  truncated: boolean;
  tracks: PassageTrack[];
}

/** Trajectoires des passages d'un site, jours locaux inclus (31 jours au plus). */
export async function fetchSiteTracks(
  siteId: number,
  dateFrom: string,
  dateTo: string,
  signal?: AbortSignal,
): Promise<SiteTracks> {
  const params = new URLSearchParams({ date_from: dateFrom, date_to: dateTo });
  const response = await apiGet<SiteTracks>(`/api/sites/${siteId}/tracks/?${params}`, signal);
  if (!Array.isArray(response?.tracks) || !response.site || !Array.isArray(response.categories)) {
    throw new ApiError("Réponse inattendue du service pour les trajectoires.");
  }
  return response;
}
