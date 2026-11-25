import { RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { fetchPassages, type Passage } from "../api/passages";
import StatusBadge from "../components/StatusBadge";
import { useSites } from "../hooks/useSites";
import { useSystemStatus } from "../hooks/useSystemStatus";

const DATE_FORMATTER = new Intl.DateTimeFormat("fr-FR", {
  timeZone: "Europe/Paris",
  dateStyle: "medium",
  timeStyle: "medium",
});

export default function DashboardPage() {
  const { state, reload } = useSystemStatus();
  const { state: sitesState } = useSites();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];
  const [passages, setPassages] = useState<Passage[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    fetchPassages({}, controller.signal)
      .then((result) => setPassages(result.results.slice(0, 5)))
      .catch(() => undefined);
    return () => controller.abort();
  }, []);

  const STATUS_LABELS: Record<Passage["status"], string> = {
    OPEN: "En cours",
    CLOSED: "Clôturé",
    INTERRUPTED: "Interrompu",
  };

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
          <span className="muted">{passages.length}</span>
        </div>
        {passages.length === 0 ? (
          <p className="empty-state">Aucun passage enregistré pour le moment.</p>
        ) : (
          <ul className="site-list">
            {passages.map((passage) => (
              <li key={passage.id} className="site-card">
                <div className="site-card-header">
                  <h3>{passage.callsign || passage.icao24}</h3>
                  <StatusBadge tone={passage.status === "OPEN" ? "positive" : "neutral"}>
                    {STATUS_LABELS[passage.status]}
                  </StatusBadge>
                </div>
                <p className="site-address">{passage.site_name}</p>
                <p className="card-meta">{new Date(passage.started_at).toLocaleString("fr-FR")}</p>
                <Link to={`/passages/${passage.id}`} className="button button--secondary">
                  Détail
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card" aria-labelledby="sites-summary-title">
        <div className="card-header">
          <h2 id="sites-summary-title">Sites actifs</h2>
          <span className="muted">{sites.filter((s) => s.is_active).length}</span>
        </div>
        {sites.length === 0 ? (
          <p className="empty-state">Aucun site configuré.</p>
        ) : (
          <p className="card-meta">
            {sites.filter((s) => s.is_active).length} site(s) actif(s) sur {sites.length}.
          </p>
        )}
      </section>
    </>
  );
}
