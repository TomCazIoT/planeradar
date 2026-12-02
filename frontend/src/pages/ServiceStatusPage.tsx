import { RefreshCw } from "lucide-react";

import StatusBadge from "../components/StatusBadge";
import { useOpenSkyStatus, type OpenSkyConnection } from "../hooks/useOpenSkyStatus";
import { useSystemStatus } from "../hooks/useSystemStatus";

const DATE_FORMATTER = new Intl.DateTimeFormat("fr-FR", {
  timeZone: "Europe/Paris",
  dateStyle: "medium",
  timeStyle: "medium",
});

const STALE_AFTER_MS = 5 * 60_000;

type Badge = { tone: "positive" | "negative" | "neutral"; label: string };

/** État de la connexion OpenSky déduit de la dernière collecte terminée. */
function openSkyBadge(connection: OpenSkyConnection | null, serverTime: string): Badge {
  if (!connection) return { tone: "neutral", label: "Inconnue" };
  const { openSky, collector } = connection;
  if (openSky.configured === false) return { tone: "negative", label: "Non configurée" };
  const age = collector.ended_at
    ? Date.parse(serverTime) - Date.parse(collector.ended_at)
    : Number.POSITIVE_INFINITY;
  if (age > STALE_AFTER_MS || collector.zones_requested === 0) {
    return { tone: "neutral", label: "Non vérifiée" };
  }
  if (collector.status === "failed") return { tone: "negative", label: "Indisponible" };
  if (collector.status === "partial") return { tone: "negative", label: "Partielle" };
  if (collector.status === "success") return { tone: "positive", label: "Connectée" };
  return { tone: "neutral", label: "Inconnue" };
}

export default function ServiceStatusPage() {
  const { state, reload: reloadSystem } = useSystemStatus();
  const { connection, reload: reloadOpenSky } = useOpenSkyStatus();
  const lastSuccess = connection?.collector.last_success_at;

  function reload() {
    reloadSystem();
    reloadOpenSky();
  }

  return (
    <>
      <header className="page-header">
        <div>
          <h1>État du service</h1>
          <p className="page-subtitle">Disponibilité des services AirTracker.</p>
        </div>
        <button type="button" className="button button--secondary" onClick={reload}>
          <RefreshCw size={16} aria-hidden="true" />
          Actualiser
        </button>
      </header>

      <section className="card" aria-labelledby="service-status-title">
        <div className="card-header">
          <h2 id="service-status-title">État du service</h2>
          {state.status === "ready" && (
            <StatusBadge tone={state.data.status === "ok" ? "positive" : "negative"}>
              {state.data.status === "ok" ? "Opérationnel" : "Dégradé"}
            </StatusBadge>
          )}
        </div>

        {state.status === "loading" && (
          <p className="muted" role="status">
            Vérification des services...
          </p>
        )}

        {state.status === "error" && (
          <div className="alert alert--error" role="alert">
            <p>{state.message}</p>
            <button type="button" className="button button--secondary" onClick={reload}>
              Réessayer
            </button>
          </div>
        )}

        {state.status === "ready" && (
          <>
            <ul className="check-list">
              <li>
                <span>Base de données</span>
                <StatusBadge tone={state.data.checks.database === "ok" ? "positive" : "negative"}>
                  {state.data.checks.database === "ok" ? "Disponible" : "Indisponible"}
                </StatusBadge>
              </li>
              <li>
                <span>Cache et file de tâches</span>
                <StatusBadge tone={state.data.checks.cache === "ok" ? "positive" : "negative"}>
                  {state.data.checks.cache === "ok" ? "Disponible" : "Indisponible"}
                </StatusBadge>
              </li>
              <li>
                <span>
                  Connexion OpenSky
                  <br />
                  <span className="muted">
                    Dernière collecte réussie :{" "}
                    {lastSuccess ? DATE_FORMATTER.format(new Date(lastSuccess)) : "Non renseigné"}
                    <br />
                    Crédits restants : {connection?.collector.quota_remaining ?? "Non renseigné"}
                  </span>
                </span>
                <StatusBadge tone={openSkyBadge(connection, state.data.server_time).tone}>
                  {openSkyBadge(connection, state.data.server_time).label}
                </StatusBadge>
              </li>
              <li>
                <span>Version de l'application</span>
                <span className="tabular">{state.data.version}</span>
              </li>
            </ul>
            <p className="card-meta">
              Dernière vérification :{" "}
              <time dateTime={state.data.server_time}>
                {DATE_FORMATTER.format(new Date(state.data.server_time))}
              </time>
            </p>
          </>
        )}
      </section>
    </>
  );
}
