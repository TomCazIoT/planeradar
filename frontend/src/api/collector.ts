import { apiGet } from "./client";

export interface CollectorStatus {
  status: "never_run" | "success" | "partial" | "failed";
  last_success_at: string | null;
  /** Champs absents tant qu'aucune collecte n'est terminée. */
  ended_at?: string;
  zones_requested?: number;
  quota_remaining?: number | null;
}

export function fetchCollectorStatus(signal?: AbortSignal): Promise<CollectorStatus> {
  return apiGet<CollectorStatus>("/api/system/collector/", signal);
}

export interface OpenSkyStatus {
  configured: boolean;
}

export function fetchOpenSkyStatus(signal?: AbortSignal): Promise<OpenSkyStatus> {
  return apiGet<OpenSkyStatus>("/api/system/opensky/", signal);
}
