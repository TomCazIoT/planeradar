export type ApiFieldErrors = Record<string, string[]>;

export class ApiError extends Error {
  readonly status?: number;
  readonly fieldErrors?: ApiFieldErrors;

  constructor(message: string, options: { status?: number; fieldErrors?: ApiFieldErrors } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = options.status;
    this.fieldErrors = options.fieldErrors;
  }
}

type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export interface ApiRequestOptions {
  method?: HttpMethod;
  body?: unknown;
  signal?: AbortSignal;
}

function readCookie(name: string): string | undefined {
  if (typeof document === "undefined") return undefined;
  const prefix = `${name}=`;
  const cookie = document.cookie
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith(prefix));
  return cookie ? decodeURIComponent(cookie.slice(prefix.length)) : undefined;
}

/**
 * Aplatit les erreurs de validation imbriquées de Django REST Framework
 * (ex. `{"data": {"sites": [{}, {"latitude": ["…"]}]}}` → `data.sites.1.latitude`).
 */
function collectFieldErrors(value: unknown, path: string, target: ApiFieldErrors): void {
  if (typeof value === "string") {
    (target[path] ??= []).push(value);
  } else if (Array.isArray(value)) {
    value.forEach((item, index) =>
      collectFieldErrors(item, typeof item === "string" ? path : `${path}.${index}`, target),
    );
  } else if (value && typeof value === "object") {
    for (const [key, item] of Object.entries(value)) {
      collectFieldErrors(item, `${path}.${key}`, target);
    }
  }
}

async function buildHttpError(response: Response): Promise<ApiError> {
  let payload: unknown;

  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (payload && typeof payload === "object") {
    const record = payload as Record<string, unknown>;

    if (typeof record.detail === "string") {
      return new ApiError(record.detail, { status: response.status });
    }

    const fieldErrors: ApiFieldErrors = {};
    for (const [field, value] of Object.entries(record)) {
      collectFieldErrors(value, field, fieldErrors);
    }

    const firstMessage = Object.values(fieldErrors)[0]?.[0];
    if (firstMessage) {
      return new ApiError(firstMessage, { status: response.status, fieldErrors });
    }
  }

  return new ApiError(`Le service a renvoyé une erreur (${response.status}).`, {
    status: response.status,
  });
}

/**
 * Effectue une requête JSON vers l'API AirTracker.
 * Les erreurs réseau et HTTP sont converties en messages compréhensibles.
 */
export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const { method = "GET", body, signal } = options;
  let response: Response;
  const csrfToken = method === "GET" ? undefined : readCookie("csrftoken");

  try {
    response = await fetch(path, {
      method,
      credentials: "same-origin",
      headers: {
        Accept: "application/json",
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (error instanceof Error && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError("Le service ne répond pas. Vérifiez que l'application est démarrée.");
  }

  if (!response.ok) {
    throw await buildHttpError(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError("La réponse du service est illisible.", { status: response.status });
  }
}

export function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  return apiRequest<T>(path, { signal });
}
