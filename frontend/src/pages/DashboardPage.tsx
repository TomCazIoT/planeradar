import { Link, useNavigate } from "react-router-dom";

import type { Passage } from "../api/passages";
import type { AircraftMarkerData } from "../components/SitesMap";
import SitesMap from "../components/SitesMap";
import StatusBadge from "../components/StatusBadge";
import { useDashboardData } from "../hooks/useDashboardData";
import { useSites } from "../hooks/useSites";
import { useSystemStatus } from "../hooks/useSystemStatus";

const STATUS_LABELS: Record<Passage["status"], string> = {
  OPEN: "En cours",
  CLOSED: "Clôturé",
  INTERRUPTED: "Interrompu",
};

function formatDate(value: string): string {
  return new Date(value).toLocaleString("fr-FR");
}

function PassageList({ passages }: { passages: Passage[] }) {
  return (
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
          <p className="card-meta">Début : {formatDate(passage.started_at)}</p>
          <Link to={`/passages/${passage.id}`} className="button button--secondary">
            Détail
          </Link>
        </li>
      ))}
    </ul>
  );
}

export default function DashboardPage() {
  const navigate = useNavigate();
  const { state: sitesState } = useSites();
  const { state: systemState } = useSystemStatus();
  const { latest, open, todayCount, collector, hasError } = useDashboardData();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];
  const openPassages = open ?? [];

  const aircraft = openPassages.flatMap((passage): AircraftMarkerData[] => {
    const position = passage.latest_position;
    return position
      ? [
          {
            id: passage.id,
            latitude: position.latitude,
            longitude: position.longitude,
            label: passage.callsign || passage.icao24,
            heading: position.heading_deg,
          },
        ]
      : [];
  });

  const alerts: string[] = [];
  if (systemState.status === "error") {
    alerts.push("L'état des services ne peut pas être vérifié.");
  } else if (systemState.status === "ready" && systemState.data.status !== "ok") {
    alerts.push("Un service de l'application est dégradé.");
  }
  if (collector?.status === "never_run") {
    alerts.push("Aucune collecte n'a encore été exécutée.");
  } else if (collector?.status === "failed") {
    alerts.push("La dernière collecte a échoué.");
  } else if (collector?.status === "partial") {
    alerts.push("La dernière collecte est incomplète.");
  }
  if (hasError || sitesState.status === "error") {
    alerts.push("Certaines données du tableau de bord sont indisponibles.");
  }

  const indicators = [
    {
      label: "Sites actifs",
      value: sitesState.status === "ready" ? sites.filter((site) => site.is_active).length : null,
    },
    { label: "Passages aujourd'hui", value: todayCount },
    { label: "Passages en cours", value: open?.length ?? null },
    {
      label: "Dernière collecte réussie",
      value: collector?.last_success_at
        ? formatDate(collector.last_success_at)
        : collector
          ? "Aucune"
          : null,
    },
  ];

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Tableau de bord</h1>
          <p className="page-subtitle">Vue d'ensemble de votre surveillance du ciel.</p>
        </div>
      </header>

      {alerts.length > 0 && (
        <div className="alert alert--error dashboard-alerts" role="alert">
          <ul>
            {alerts.map((message) => (
              <li key={message}>{message}</li>
            ))}
          </ul>
          <Link to="/etat-du-service">Voir l'état du service</Link>
        </div>
      )}

      <dl className="stat-grid">
        {indicators.map(({ label, value }) => (
          <div key={label} className="card stat">
            <dt>{label}</dt>
            <dd className="tabular">{value ?? "Indisponible"}</dd>
          </div>
        ))}
      </dl>

      <section className="card" aria-labelledby="surveillance-map-title">
        <div className="card-header">
          <h2 id="surveillance-map-title">Carte de surveillance</h2>
        </div>
        <SitesMap
          sites={sites}
          aircraft={aircraft}
          passages={openPassages}
          onAircraftClick={(id) => navigate(`/passages/${id}`)}
        />
      </section>

      <section className="card" aria-labelledby="open-passages-title">
        <div className="card-header">
          <h2 id="open-passages-title">Passages en cours</h2>
        </div>
        {open === null ? (
          <p className="empty-state">Passages en cours indisponibles pour le moment.</p>
        ) : open.length === 0 ? (
          <p className="empty-state">Aucun passage en cours.</p>
        ) : (
          <PassageList passages={open} />
        )}
      </section>

      <section className="card" aria-labelledby="latest-passages-title">
        <div className="card-header">
          <h2 id="latest-passages-title">Derniers passages</h2>
        </div>
        {latest === null ? (
          <p className="empty-state">Derniers passages indisponibles pour le moment.</p>
        ) : latest.length === 0 ? (
          <p className="empty-state">Aucun passage enregistré pour le moment.</p>
        ) : (
          <PassageList passages={latest} />
        )}
      </section>
    </>
  );
}
