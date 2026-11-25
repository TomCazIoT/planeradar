import { useEffect, useState } from "react";

import { fetchSystemStatus, type SystemStatus } from "../api/system";

export type SystemStatusState =
  | { status: "loading" }
  | { status: "ready"; data: SystemStatus }
  | { status: "error"; message: string };

const REFRESH_INTERVAL_MS = 30_000;

/**
 * Charge l'état du système et le rafraîchit périodiquement.
 * Toute requête est annulée au démontage du composant.
 */
export function useSystemStatus() {
  const [state, setState] = useState<SystemStatusState>({ status: "loading" });
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    const load = async () => {
      try {
        const data = await fetchSystemStatus(controller.signal);
        setState({ status: "ready", data });
      } catch (error) {
        if (controller.signal.aborted) {
          return;
        }
        setState({
          status: "error",
          message: error instanceof Error ? error.message : "Erreur inconnue.",
        });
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
    state,
    reload: () => setReloadToken((token) => token + 1),
  };
}
