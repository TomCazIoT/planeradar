import { useEffect, useState } from "react";

export type RequestState<T> =
  | { status: "idle" }
  | { status: "loading"; previous: T | null }
  | { status: "ready"; data: T }
  | { status: "error"; message: string };

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Données indisponibles.";
}

/**
 * Charge une ressource et annule la requête précédente lorsque les paramètres
 * changent. `key` résume entièrement les paramètres de `request` ; `request` à
 * `null` : rien à charger.
 */
export function useAbortableRequest<T>(
  request: ((signal: AbortSignal) => Promise<T>) | null,
  key: string,
): RequestState<T> {
  const [state, setState] = useState<{ key: string; value: RequestState<T> }>({
    key: "",
    value: { status: "idle" },
  });

  useEffect(() => {
    if (request === null) return;
    const controller = new AbortController();
    request(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setState({ key, value: { status: "ready", data } });
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setState({ key, value: { status: "error", message: errorMessage(error) } });
        }
      });
    return () => controller.abort();
    // `key` résume entièrement `request` : inutile de dépendre de sa référence.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  if (request === null) return { status: "idle" };
  if (state.key === key) return state.value;
  // Paramètres modifiés, réponse attendue : garder l'affichage précédent.
  const previous = state.value.status === "ready" ? state.value.data : null;
  return { status: "loading", previous };
}

/** Données à afficher : réponse courante, ou précédente pendant un rechargement. */
export function displayedData<T>(state: RequestState<T>): T | null {
  if (state.status === "ready") return state.data;
  if (state.status === "loading") return state.previous;
  return null;
}
