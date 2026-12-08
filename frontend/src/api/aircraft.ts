import { ApiError, apiGet } from "./client";
import type { PassagePage } from "./passages";

export interface Aircraft {
  icao24: string;
  /** Dernier indicatif reçu. */
  callsign: string;
  registration: string;
  manufacturer: string;
  model: string;
  aircraft_type: string;
  category: { key: string; label: string; inferred: boolean };
}

export async function fetchAircraft(icao24: string, signal?: AbortSignal): Promise<Aircraft> {
  const aircraft = await apiGet<Aircraft>(`/api/aircraft/${encodeURIComponent(icao24)}/`, signal);
  if (!aircraft?.icao24 || !aircraft.category) {
    throw new ApiError("Réponse inattendue du service pour l'aéronef.");
  }
  return aircraft;
}

/** Une page des passages de l'aéronef, du plus récent au plus ancien. */
export async function fetchAircraftPassages(
  icao24: string,
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<PassagePage> {
  const response = await apiGet<PassagePage>(
    `/api/aircraft/${encodeURIComponent(icao24)}/passages/?page=${page}&page_size=${pageSize}`,
    signal,
  );
  if (typeof response?.count !== "number" || !Array.isArray(response.results)) {
    throw new ApiError("Réponse inattendue du service pour les passages de l'aéronef.");
  }
  return response;
}
