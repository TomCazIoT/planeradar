import { useEffect, useState } from "react";

import {
  fetchProfile,
  fetchTimeline,
  type Granularity,
  type ProfilePeriod,
  type ProfileStatistics,
  type StatisticsFilters,
  type TimelineStatistics,
} from "../api/statistics";

export type StatisticsState<T> =
  | { status: "idle" }
  | { status: "loading"; previous: T | null }
  | { status: "ready"; data: T }
  | { status: "error"; message: string };

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Statistiques indisponibles.";
}

/**
 * Charge une ressource statistique et annule la requête précédente lorsque les
 * paramètres changent. `request` à `null` : rien à charger (paramètres invalides).
 */
function useStatisticsRequest<T>(
  request: ((signal: AbortSignal) => Promise<T>) | null,
  key: string,
): StatisticsState<T> {
  const [state, setState] = useState<{ key: string; value: StatisticsState<T> }>({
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

export function useTimelineStatistics(
  filters: StatisticsFilters,
  granularity: Granularity | null,
): StatisticsState<TimelineStatistics> {
  const key = JSON.stringify([filters, granularity]);
  return useStatisticsRequest(
    granularity === null ? null : (signal) => fetchTimeline(filters, granularity, signal),
    key,
  );
}

export function useProfileStatistics(
  filters: StatisticsFilters,
  period: ProfilePeriod | null,
): StatisticsState<ProfileStatistics> {
  const key = JSON.stringify([filters, period]);
  return useStatisticsRequest(
    period === null ? null : (signal) => fetchProfile(filters, period, signal),
    key,
  );
}
