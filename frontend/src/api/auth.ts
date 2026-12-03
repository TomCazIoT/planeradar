import { apiGet, apiRequest } from "./client";

export interface SessionInfo {
  authenticated: boolean;
  username: string | null;
  /** Compte administrateur (superutilisateur) : configuration modifiable. */
  is_superuser?: boolean;
  /** Mot de passe provisoire : rien d'autre n'est accessible avant de le changer. */
  must_change_password?: boolean;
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

export function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  return apiRequest("/api/auth/password/", {
    method: "POST",
    body: { current_password: currentPassword, new_password: newPassword },
  });
}
