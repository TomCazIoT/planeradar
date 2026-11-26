import { apiGet, apiRequest } from "./client";

export interface SessionInfo {
  authenticated: boolean;
  username: string | null;
  csrf_token: string;
}

export function fetchSession(signal?: AbortSignal): Promise<SessionInfo> {
  return apiGet<SessionInfo>("/api/auth/session/", signal);
}

export function login(
  username: string,
  password: string,
): Promise<Omit<SessionInfo, "csrf_token">> {
  return apiRequest("/api/auth/login/", {
    method: "POST",
    body: { username, password },
  });
}

export function logout(): Promise<void> {
  return apiRequest("/api/auth/logout/", { method: "POST" });
}
