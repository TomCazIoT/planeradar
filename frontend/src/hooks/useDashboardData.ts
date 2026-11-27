import { useEffect, useState } from "react";

import { fetchCollectorStatus, type CollectorStatus } from "../api/collector";
import { fetchOpenPassages, fetchPassageCount, fetchPassages, type Passage } from "../api/passages";

const REFRESH_INTERVAL_MS = 30_000;

// Fuseau par défaut du backend, qui délimite la journée côté API.
const DAY_FORMATTER = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" });

export interface DashboardData {
  /** `null` : donnée indisponible (en cours de chargement ou en erreur). */
  latest: Passage[] | null;
  open: Passage[] | null;
  todayCount: number | null;
  collector: CollectorStatus | null;
  hasError: boolean;
}

const INITIAL_DATA: DashboardData = {
  latest: null,
  open: null,
  todayCount: null,
  collector: null,
  hasError: false,
};

function valueOrNull<T>(result: PromiseSettledResult<T>): T | null {
  return result.status === "fulfilled" ? result.value : null;
}

/** Charge les données du tableau de bord et les rafraîchit périodiquement. */
export function useDashboardData(): DashboardData {
  const [data, setData] = useState<DashboardData>(INITIAL_DATA);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;

    const load = async () => {
      const results = await Promise.allSettled([
        fetchPassages({}, signal),
        fetchOpenPassages(signal),
        fetchPassageCount(DAY_FORMATTER.format(new Date()), signal),
        fetchCollectorStatus(signal),
      ]);
      if (signal.aborted) return;
      const [latest, open, todayCount, collector] = results;
      setData({
        latest: valueOrNull(latest)?.results.slice(0, 5) ?? null,
        open: valueOrNull(open),
        todayCount: valueOrNull(todayCount),
        collector: valueOrNull(collector),
        hasError: results.some((result) => result.status === "rejected"),
      });
    };

    void load();
    const timer = window.setInterval(() => void load(), REFRESH_INTERVAL_MS);

    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, []);

  return data;
}
