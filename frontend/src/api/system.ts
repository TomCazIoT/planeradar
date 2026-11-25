import { apiGet } from "./client";

export type CheckStatus = "ok" | "error";

export interface SystemStatus {
  status: "ok" | "degraded";
  version: string;
  server_time: string;
  timezone: string;
  checks: {
    database: CheckStatus;
    cache: CheckStatus;
  };
}

export function fetchSystemStatus(signal?: AbortSignal): Promise<SystemStatus> {
  return apiGet<SystemStatus>("/api/system/status/", signal);
}
