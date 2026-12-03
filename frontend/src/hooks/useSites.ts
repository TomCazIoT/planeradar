import { useEffect, useState } from "react";

import { fetchSites, type Site } from "../api/sites";

export type SitesState =
  { status: "loading" } | { status: "ready"; sites: Site[] } | { status: "error"; message: string };

/** Charge la liste des sites et permet de la rafraîchir. */
export function useSites({ includeArchived = false } = {}) {
  const [state, setState] = useState<SitesState>({ status: "loading" });
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    const load = async () => {
      try {
        const sites = await fetchSites(controller.signal, includeArchived);
        setState({ status: "ready", sites });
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

    return () => controller.abort();
  }, [reloadToken, includeArchived]);

  return {
    state,
    reload: () => setReloadToken((token) => token + 1),
  };
}
