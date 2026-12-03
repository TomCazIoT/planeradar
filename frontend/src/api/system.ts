import { ApiError, apiGet, apiRequest } from "./client";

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

/** Réglages modifiables depuis l'interface. */
export interface EditableSettings {
  collection_interval_s: number;
  collection_margin_m: number;
  default_site_radius_m: number;
  /** `null` : conservation illimitée. */
  position_retention_days: number | null;
  unlinked_track_retention_minutes: number;
  max_sites: number;
}

export type SettingName = keyof EditableSettings;

export interface SettingBounds {
  min: number;
  max: number;
  unit: string;
}

export interface SettingsResponse {
  settings: EditableSettings & { updated_at: string; updated_by: string | null };
  /** Valeurs initiales issues de l'environnement. */
  defaults: EditableSettings;
  bounds: Record<SettingName, SettingBounds>;
  can_edit: boolean;
  system: {
    timezone: string;
    app_version: string;
    opensky_configured: boolean;
    aircraft_db_url: string;
    collector_tick_s: number;
    exit_tolerance_m: number;
    max_gap_seconds: number;
  };
}

export interface ExportFile {
  format: string;
  version: number;
  exported_at?: string;
  app_version?: string;
  settings: EditableSettings;
  sites: {
    name: string;
    address: string;
    latitude: number;
    longitude: number;
    radius_m: number;
    is_active?: boolean;
    archived?: boolean;
  }[];
}

export type ImportMode = "merge" | "replace";

export interface ImportOptions {
  mode: ImportMode;
  include_settings: boolean;
  include_sites: boolean;
}

export interface ImportResult {
  applied: boolean;
  settings_changes: { field: SettingName; current: number | null; new: number | null }[];
  sites_created: string[];
  sites_updated: string[];
  sites_unchanged: string[];
  sites_archived: string[];
}

export type ResetCategory = "history" | "collections" | "sites" | "settings";

function checkSettingsResponse(response: SettingsResponse): SettingsResponse {
  if (!response?.settings || !response.bounds || !response.system) {
    throw new ApiError("Réponse inattendue du service pour les réglages.");
  }
  return response;
}

export async function fetchAppSettings(signal?: AbortSignal): Promise<SettingsResponse> {
  return checkSettingsResponse(await apiGet<SettingsResponse>("/api/system/settings/", signal));
}

export async function updateAppSettings(
  changes: Partial<EditableSettings>,
): Promise<SettingsResponse> {
  return checkSettingsResponse(
    await apiRequest<SettingsResponse>("/api/system/settings/", { method: "PATCH", body: changes }),
  );
}

/** Identifiants OpenSky ; le secret n'est jamais renvoyé par le serveur. */
export interface OpenSkyCredentials {
  source: "interface" | "environment" | "none";
  configured: boolean;
  /** Un secret est enregistré mais ne peut plus être déchiffré. */
  unreadable: boolean;
  /** Client ID saisi dans l'interface (vide sans saisie). */
  client_id: string;
  secret_set: boolean;
  updated_at: string | null;
  updated_by: string | null;
}

const CREDENTIALS_PATH = "/api/system/opensky-credentials/";

function checkCredentials(response: OpenSkyCredentials): OpenSkyCredentials {
  if (!response?.source) {
    throw new ApiError("Réponse inattendue du service pour les identifiants OpenSky.");
  }
  return response;
}

export async function fetchOpenSkyCredentials(signal?: AbortSignal): Promise<OpenSkyCredentials> {
  return checkCredentials(await apiGet<OpenSkyCredentials>(CREDENTIALS_PATH, signal));
}

export async function saveOpenSkyCredentials(
  clientId: string,
  clientSecret: string,
): Promise<OpenSkyCredentials> {
  return checkCredentials(
    await apiRequest<OpenSkyCredentials>(CREDENTIALS_PATH, {
      method: "PUT",
      body: { client_id: clientId, client_secret: clientSecret },
    }),
  );
}

export async function deleteOpenSkyCredentials(): Promise<OpenSkyCredentials> {
  return checkCredentials(
    await apiRequest<OpenSkyCredentials>(CREDENTIALS_PATH, { method: "DELETE" }),
  );
}

export function fetchExport(): Promise<ExportFile> {
  return apiGet<ExportFile>("/api/system/export/");
}

export function importConfiguration(
  data: ExportFile,
  options: ImportOptions,
  dryRun: boolean,
): Promise<ImportResult> {
  return apiRequest<ImportResult>("/api/system/import/", {
    method: "POST",
    body: { data, ...options, dry_run: dryRun },
  });
}

export function resetData(
  categories: ResetCategory[],
  confirmation: string,
): Promise<{ deleted: Record<string, number> }> {
  return apiRequest("/api/system/reset/", { method: "POST", body: { categories, confirmation } });
}

/** Lit un fichier d'export choisi par l'utilisateur (contrôle minimal, le backend valide). */
export async function readExportFile(file: File): Promise<ExportFile> {
  let parsed: unknown;
  try {
    parsed = JSON.parse(await file.text());
  } catch {
    throw new ApiError("Ce fichier n'est pas un JSON valide.");
  }
  if (!parsed || typeof parsed !== "object" || !("sites" in parsed) || !("settings" in parsed)) {
    throw new ApiError("Ce fichier n'est pas un export AirTracker.");
  }
  return parsed as ExportFile;
}
