import { ApiError, apiGet, apiRequest } from "./client";

export interface UserAccount {
  id: number;
  username: string;
  email: string;
  is_superuser: boolean;
  is_active: boolean;
  must_change_password: boolean;
  last_login: string | null;
  date_joined: string;
}

export interface UserPage {
  count: number;
  results: UserAccount[];
}

/** Mot de passe provisoire : renvoyé une seule fois par le serveur. */
export interface IssuedPassword {
  user: UserAccount;
  temporary_password: string;
}

export async function fetchUsers(
  page: number,
  pageSize: number,
  signal?: AbortSignal,
): Promise<UserPage> {
  const response = await apiGet<UserPage>(`/api/users/?page=${page}&page_size=${pageSize}`, signal);
  if (typeof response?.count !== "number" || !Array.isArray(response.results)) {
    throw new ApiError("Réponse inattendue du service pour les utilisateurs.");
  }
  return response;
}

export function createUser(username: string, email: string): Promise<IssuedPassword> {
  return apiRequest("/api/users/", { method: "POST", body: { username, email } });
}

export function resetUserPassword(id: number): Promise<IssuedPassword> {
  return apiRequest(`/api/users/${id}/reset-password/`, { method: "POST" });
}

export function setUserActive(id: number, isActive: boolean): Promise<UserAccount> {
  return apiRequest(`/api/users/${id}/`, { method: "PATCH", body: { is_active: isActive } });
}

export function deleteUser(id: number): Promise<void> {
  return apiRequest(`/api/users/${id}/`, { method: "DELETE" });
}
