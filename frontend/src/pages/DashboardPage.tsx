import { RefreshCw } from "lucide-react";

import StatusBadge from "../components/StatusBadge";
import { useSystemStatus } from "../hooks/useSystemStatus";

const DATE_FORMATTER = new Intl.DateTimeFormat("fr-FR", {
  timeZone: "Europe/Paris",
  dateStyle: "medium",
  timeStyle: "medium",
});

export default function DashboardPage() {
  const { state, reload } = useSystemStatus();

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Tableau de bord</h1>
          <p className="page-subtitle">Vue d'ensemble de votre surveillance du ciel.</p>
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

      <section className="card" aria-labelledby="latest-passages-title">
        <div className="card-header">
          <h2 id="latest-passages-title">Derniers passages</h2>
        </div>
        <p className="empty-state">Aucun passage enregistré pour le moment.</p>
        <p className="card-meta">
          Les passages apparaîtront ici dès que la collecte auprès d'OpenSky sera active.
        </p>
      </section>
    </>
  );
}
