import { apiGet, apiRequest } from "./client";

export interface SessionInfo {
  authenticated: boolean;
  username: string | null;
  /** Compte administrateur (superutilisateur) : configuration modifiable. */
  is_superuser?: boolean;
  csrf_token: string;
}

export function fetchSession(signal?: AbortSignal): Promise<SessionInfo> {
  return apiGet<SessionInfo>("/api/auth/session/", signal);
}

export interface LoginCredentials {
  username: string;
  password: string;
  rememberMe: boolean;
}

export function login({
  username,
  password,
  rememberMe,
}: LoginCredentials): Promise<Omit<SessionInfo, "csrf_token">> {
  return apiRequest("/api/auth/login/", {
    method: "POST",
    body: { username, password, remember_me: rememberMe },
  });
}

export function logout(): Promise<void> {
  return apiRequest("/api/auth/logout/", { method: "POST" });
}
