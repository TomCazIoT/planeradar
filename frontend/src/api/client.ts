export class ApiError extends Error {
  readonly status?: number;

  constructor(message: string, status?: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/**
 * Effectue une requête GET JSON vers l'API AirTracker.
 * Les erreurs réseau et HTTP sont converties en messages compréhensibles.
 */
export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;

  try {
    response = await fetch(path, {
      headers: { Accept: "application/json" },
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError("Le service ne répond pas. Vérifiez que l'application est démarrée.");
  }

  if (!response.ok) {
    throw new ApiError(`Le service a renvoyé une erreur (${response.status}).`, response.status);
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError("La réponse du service est illisible.");
  }
}
