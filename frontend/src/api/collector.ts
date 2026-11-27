import { apiGet } from "./client";

export interface CollectorStatus {
  status: "never_run" | "success" | "partial" | "failed";
  last_success_at: string | null;
}

export function fetchCollectorStatus(signal?: AbortSignal): Promise<CollectorStatus> {
  return apiGet<CollectorStatus>("/api/system/collector/", signal);
}
