import { useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { fetchPassagePage, type Passage } from "../api/passages";

export const LATEST_PASSAGES_PAGE_SIZE = 10;
const REFRESH_INTERVAL_MS = 30_000;

interface LoadedPage {
  /** Page à laquelle correspondent `passages` et `count`. */
  page: number;
  /** `null` : page indisponible (chargement initial ou erreur). */
  passages: Passage[] | null;
  count: number | null;
}

export interface LatestPassages extends LoadedPage {
  /** Page demandée ; diffère de `page` tant que son chargement n'est pas terminé. */
  requestedPage: number;
  pageCount: number;
  loading: boolean;
  setPage: (page: number) => void;
}

/** Charge une page des derniers passages et la rafraîchit périodiquement. */
export function useLatestPassages(): LatestPassages {
  const [requestedPage, setRequestedPage] = useState(1);
  const [loaded, setLoaded] = useState<LoadedPage>({ page: 0, passages: null, count: null });

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;

    const load = async () => {
      try {
        const result = await fetchPassagePage(requestedPage, LATEST_PASSAGES_PAGE_SIZE, signal);
        if (signal.aborted) return;
        setLoaded({ page: requestedPage, passages: result.results, count: result.count });
      } catch (error) {
        if (signal.aborted) return;
        // La page demandée n'existe plus (passages purgés) : revenir au début.
        if (error instanceof ApiError && error.status === 404 && requestedPage > 1) {
          setRequestedPage(1);
          return;
        }
        setLoaded({ page: requestedPage, passages: null, count: null });
      }
    };

    void load();
    const timer = window.setInterval(() => void load(), REFRESH_INTERVAL_MS);

    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [requestedPage]);

  const pageCount =
    loaded.count === null ? 1 : Math.max(1, Math.ceil(loaded.count / LATEST_PASSAGES_PAGE_SIZE));

  return {
    ...loaded,
    requestedPage,
    pageCount,
    loading: loaded.page !== requestedPage,
    setPage: setRequestedPage,
  };
}
