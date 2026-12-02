import { useEffect, useState } from "react";

import {
  fetchCollectorStatus,
  fetchOpenSkyStatus,
  type CollectorStatus,
  type OpenSkyStatus,
} from "../api/collector";

const REFRESH_INTERVAL_MS = 30_000;

export interface OpenSkyConnection {
  openSky: OpenSkyStatus;
  collector: CollectorStatus;
}

/** Configuration OpenSky et dernière collecte ; `null` si indisponibles. */
export function useOpenSkyStatus() {
  const [connection, setConnection] = useState<OpenSkyConnection | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    const load = async () => {
      try {
        const [openSky, collector] = await Promise.all([
          fetchOpenSkyStatus(controller.signal),
          fetchCollectorStatus(controller.signal),
        ]);
        if (!controller.signal.aborted) setConnection({ openSky, collector });
      } catch {
        if (!controller.signal.aborted) setConnection(null);
      }
    };

    void load();
    const timer = window.setInterval(() => void load(), REFRESH_INTERVAL_MS);

    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [reloadToken]);

  return {
    connection,
    reload: () => setReloadToken((token) => token + 1),
  };
}
