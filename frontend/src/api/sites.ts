import { apiRequest } from "./client";

export interface Site {
  id: number;
  name: string;
  address: string;
  latitude: number;
  longitude: number;
  radius_m: number;
  is_active: boolean;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface SiteInput {
  name: string;
  address: string;
  latitude: number;
  longitude: number;
  radius_m: number;
  is_active: boolean;
}

export interface GeocodingResult {
  label: string;
  latitude: number;
  longitude: number;
}

interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

interface GeocodingResponse {
  results: GeocodingResult[];
}

function toRelativePath(url: string): string {
  try {
    const parsed = new URL(url, window.location.origin);
    return `${parsed.pathname}${parsed.search}`;
  } catch {
    return url;
  }
}

/** Charge tous les sites, page par page, dans la limite de sécurité. */
export async function fetchSites(signal?: AbortSignal, includeArchived = false): Promise<Site[]> {
  const sites: Site[] = [];
  let path: string | null =
    `/api/sites/?page_size=100${includeArchived ? "&include_archived=true" : ""}`;
  let pageCount = 0;

  while (path && pageCount < 20) {
    const page: PaginatedResponse<Site> = await apiRequest<PaginatedResponse<Site>>(path, {
      signal,
    });
    sites.push(...page.results);
    path = page.next ? toRelativePath(page.next) : null;
    pageCount += 1;
  }

  return sites;
}

export function createSite(input: SiteInput): Promise<Site> {
  return apiRequest<Site>("/api/sites/", { method: "POST", body: input });
}

export function updateSite(id: number, input: Partial<SiteInput>): Promise<Site> {
  return apiRequest<Site>(`/api/sites/${id}/`, { method: "PATCH", body: input });
}

export function archiveSite(id: number): Promise<void> {
  return apiRequest<void>(`/api/sites/${id}/`, { method: "DELETE" });
}

/** Désarchive un site, qui redevient actif (refusé au-delà de la limite). */
export function restoreSite(id: number): Promise<Site> {
  return apiRequest<Site>(`/api/sites/${id}/restore/`, { method: "POST" });
}

/** Historique qui disparaît avec un site supprimé définitivement. */
export interface SiteHistory {
  passages: number;
  track_points: number;
}

export function fetchSiteHistory(id: number): Promise<SiteHistory> {
  return apiRequest<SiteHistory>(`/api/sites/${id}/permanent/`);
}

/** Supprime définitivement le site et son historique (administrateurs). */
export function deleteSite(id: number): Promise<SiteHistory> {
  return apiRequest<SiteHistory>(`/api/sites/${id}/permanent/`, { method: "DELETE" });
}

/** Réglages utiles à la page Sites, ouverts à tous les comptes. */
export interface SiteOptions {
  default_site_radius_m: number;
  max_sites: number;
  /** Seul un administrateur règle la limite. */
  can_change_limit: boolean;
}

export function fetchSiteOptions(signal?: AbortSignal): Promise<SiteOptions> {
  return apiRequest<SiteOptions>("/api/sites/options/", { signal });
}

export async function searchAddresses(query: string): Promise<GeocodingResult[]> {
  const response = await apiRequest<GeocodingResponse>("/api/geocoding/search/", {
    method: "POST",
    body: { query },
  });
  return response.results;
}
