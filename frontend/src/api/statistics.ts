import { ApiError, apiGet } from "./client";

export type AircraftCategoryKey =
  "jet" | "turboprop" | "piston" | "helicopter" | "other" | "unknown";
export type Granularity = "hour" | "day" | "week" | "month";
export type ProfilePeriod = "day" | "week" | "year";

export interface CategoryInfo {
  key: AircraftCategoryKey;
  label: string;
}

export type CategoryValues = Partial<Record<AircraftCategoryKey, number>>;

export interface StatisticsFilters {
  /** Jours locaux AAAA-MM-JJ, bornes incluses. */
  dateFrom: string;
  dateTo: string;
  siteId: number | null;
}

export interface TimelineBucket {
  /** Début de la tranche, heure locale avec décalage (ex. 2026-12-01T00:00:00+01:00). */
  start: string;
  total: number;
  counts: CategoryValues;
  /** Heures de la tranche pendant lesquelles une collecte a abouti. */
  collected_hours: number;
}

export interface TimelineStatistics {
  granularity: Granularity;
  timezone: string;
  categories: CategoryInfo[];
  buckets: TimelineBucket[];
}

export interface ProfileSlot {
  /** Heure (0-23), jour ISO (1 = lundi) ou mois (1-12). */
  slot: number;
  total: number;
  counts: CategoryValues;
  collected_hours: number;
  /** `null` : aucune heure collectée sur ce créneau. */
  average: number | null;
  averages: CategoryValues;
}

export interface ProfileStatistics {
  period: ProfilePeriod;
  unit: "per_hour" | "per_day";
  timezone: string;
  collected_hours: number;
  categories: CategoryInfo[];
  slots: ProfileSlot[];
}

function filterParams(filters: StatisticsFilters): URLSearchParams {
  const params = new URLSearchParams({ date_from: filters.dateFrom, date_to: filters.dateTo });
  if (filters.siteId !== null) params.set("site", String(filters.siteId));
  return params;
}

function unexpectedResponse(): ApiError {
  return new ApiError("Réponse inattendue du service pour les statistiques.");
}

export async function fetchTimeline(
  filters: StatisticsFilters,
  granularity: Granularity,
  signal?: AbortSignal,
): Promise<TimelineStatistics> {
  const params = filterParams(filters);
  params.set("granularity", granularity);
  const response = await apiGet<TimelineStatistics>(`/api/statistics/timeline/?${params}`, signal);
  if (!Array.isArray(response?.buckets) || !Array.isArray(response.categories)) {
    throw unexpectedResponse();
  }
  return response;
}

export async function fetchProfile(
  filters: StatisticsFilters,
  period: ProfilePeriod,
  signal?: AbortSignal,
): Promise<ProfileStatistics> {
  const params = filterParams(filters);
  params.set("period", period);
  const response = await apiGet<ProfileStatistics>(`/api/statistics/profile/?${params}`, signal);
  if (!Array.isArray(response?.slots) || !Array.isArray(response.categories)) {
    throw unexpectedResponse();
  }
  return response;
}

export interface HeatmapCell {
  /** Jour ISO (1 = lundi). */
  weekday: number;
  hour: number;
  total: number;
  collected_hours: number;
  /** `null` : créneau jamais collecté. */
  average: number | null;
}

export interface HeatmapStatistics {
  unit: "per_hour";
  timezone: string;
  collected_hours: number;
  cells: HeatmapCell[];
}

export async function fetchHeatmap(
  filters: StatisticsFilters,
  signal?: AbortSignal,
): Promise<HeatmapStatistics> {
  const response = await apiGet<HeatmapStatistics>(
    `/api/statistics/heatmap/?${filterParams(filters)}`,
    signal,
  );
  if (!Array.isArray(response?.cells)) throw unexpectedResponse();
  return response;
}
