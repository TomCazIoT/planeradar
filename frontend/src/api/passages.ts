import { ApiError, apiGet } from "./client";

export interface PassagePosition {
  id: number;
  observed_at: string;
  latitude: number;
  longitude: number;
  altitude_baro_m: number | null;
  altitude_geo_m: number | null;
  velocity_mps: number | null;
  heading_deg: number | null;
  vertical_rate_mps: number | null;
  is_interpolated: boolean;
}

export interface Passage {
  id: number;
  site_id: number;
  site_name: string;
  icao24: string;
  callsign: string;
  aircraft_manufacturer?: string;
  aircraft_model?: string | null;
  aircraft_type?: string;
  aircraft_registration?: string;
  started_at: string;
  ended_at: string | null;
  status: "OPEN" | "CLOSED" | "INTERRUPTED";
  entry_time_estimated: boolean;
  exit_time_estimated: boolean;
  min_distance_m: number | null;
  min_altitude_m: number | null;
  max_altitude_m: number | null;
  avg_velocity_mps: number | null;
  entry_heading: number | null;
  exit_heading: number | null;
  position_count: number;
  duration_seconds: number | null;
  latest_position?: PassagePosition | null;
  positions?: PassagePosition[];
}

interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface PassageFilters {
  site?: number;
  icao24?: string;
  callsign?: string;
  status?: string;
  date_from?: string;
  date_to?: string;
  min_duration?: number;
}

function toRelativePath(url: string): string {
  try {
    const parsed = new URL(url, window.location.origin);
    return `${parsed.pathname}${parsed.search}`;
  } catch {
    return url;
  }
}

export async function fetchPassages(
  filters: PassageFilters = {},
  signal?: AbortSignal,
): Promise<{ count: number; results: Passage[] }> {
  const params = new URLSearchParams();
  if (filters.site) params.set("site", String(filters.site));
  if (filters.icao24) params.set("icao24", filters.icao24);
  if (filters.callsign) params.set("callsign", filters.callsign);
  if (filters.status) params.set("status", filters.status);
  if (filters.date_from) params.set("date_from", filters.date_from);
  if (filters.date_to) params.set("date_to", filters.date_to);
  if (filters.min_duration) params.set("min_duration", String(filters.min_duration));
  params.set("page_size", "100");

  const passages: Passage[] = [];
  let path: string | null = `/api/passages/?${params.toString()}`;
  let count = 0;
  let pages = 0;

  while (path && pages < 20) {
    const page: PaginatedResponse<Passage> = await apiGet<PaginatedResponse<Passage>>(path, signal);
    passages.push(...page.results);
    count = page.count;
    path = page.next ? toRelativePath(page.next) : null;
    pages += 1;
  }

  return { count, results: passages };
}

export async function fetchOpenPassages(signal?: AbortSignal): Promise<Passage[]> {
  const result = await fetchPassages({ status: "OPEN" }, signal);
  return result.results;
}

export interface PassagePage {
  count: number;
  results: Passage[];
}

/** Une page de passages, du plus récent au plus ancien (`page` commence à 1). */
export async function fetchPassagePage(
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<PassagePage> {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  const response = await apiGet<PaginatedResponse<Passage>>(`/api/passages/?${params}`, signal);
  if (typeof response?.count !== "number" || !Array.isArray(response.results)) {
    throw new ApiError("Réponse inattendue du service pour la liste des passages.");
  }
  return { count: response.count, results: response.results };
}

/** Nombre de passages commencés le jour donné (AAAA-MM-JJ). */
export async function fetchPassageCount(day: string, signal?: AbortSignal): Promise<number> {
  const params = new URLSearchParams({ date_from: day, date_to: day, page_size: "1" });
  const page = await apiGet<PaginatedResponse<Passage>>(`/api/passages/?${params}`, signal);
  return page.count;
}

export function fetchPassage(id: number): Promise<Passage> {
  return apiGet<Passage>(`/api/passages/${id}/`);
}

export function fetchPassagePositions(id: number): Promise<PassagePosition[]> {
  return apiGet<PassagePosition[]>(`/api/passages/${id}/positions/`);
}

export function fetchSitePassages(siteId: number): Promise<Passage[]> {
  return apiGet<Passage[]>(`/api/sites/${siteId}/passages/`);
}

export function fetchSiteStatistics(siteId: number): Promise<SiteStatistics> {
  return apiGet<SiteStatistics>(`/api/sites/${siteId}/statistics/`);
}

export interface SiteStatistics {
  site_id: number;
  site_name: string;
  total_passages: number;
  open_passages: number;
  closed_passages: number;
  interrupted_passages: number;
  today_passages: number;
  average_min_distance_m: number | null;
  average_velocity_mps: number | null;
  average_duration_seconds: number | null;
}
