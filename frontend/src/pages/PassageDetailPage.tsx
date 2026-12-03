import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Circle, MapContainer, Polyline, TileLayer } from "react-leaflet";

import {
  fetchPassage,
  fetchPassagePositions,
  type Passage,
  type PassagePosition,
} from "../api/passages";
import { TILE_ATTRIBUTION, TILE_URL } from "../config/map";

const STATUS_LABELS: Record<Passage["status"], string> = {
  OPEN: "En cours",
  CLOSED: "Clôturé",
  INTERRUPTED: "Interrompu",
};

function formatDateTime(value: string): string {
  return new Date(value).toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function formatDuration(seconds: number | null): string {
  if (seconds === null) return "—";
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return minutes > 0 ? `${minutes} min ${rest} s` : `${rest} s`;
}

/** Constructeur et modèle ; à défaut du modèle, le code type OACI. */
function formatAircraft(passage: Passage): string {
  const manufacturer = passage.aircraft_manufacturer ?? "";
  const model = passage.aircraft_model ?? "";
  const type = passage.aircraft_type ? `Type ${passage.aircraft_type}` : "";
  const detail = model || type;
  if (detail.toLowerCase().startsWith(manufacturer.toLowerCase())) {
    return detail || "Non renseigné";
  }
  return [manufacturer, detail].filter(Boolean).join(" — ") || "Non renseigné";
}

export default function PassageDetailPage() {
  const { id } = useParams<{ id: string }>();
  const passageId = Number(id);
  const [passage, setPassage] = useState<Passage | null>(null);
  const [positions, setPositions] = useState<PassagePosition[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!Number.isFinite(passageId)) {
      return;
    }

    const controller = new AbortController();

    Promise.all([fetchPassage(passageId), fetchPassagePositions(passageId)])
      .then(([detail, pos]) => {
        setPassage(detail);
        setPositions(pos);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Chargement impossible.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [passageId]);

  if (!Number.isFinite(passageId)) {
    return (
      <div className="alert alert--error" role="alert">
        <p>Identifiant de passage invalide.</p>
      </div>
    );
  }

  if (loading) {
    return <p className="muted">Chargement...</p>;
  }
  if (error || !passage) {
    return (
      <div className="alert alert--error" role="alert">
        <p>{error ?? "Passage introuvable."}</p>
      </div>
    );
  }

  const polyline = positions.map((p) => [p.latitude, p.longitude] as [number, number]);
  const center: [number, number] = positions.length
    ? [positions[0].latitude, positions[0].longitude]
    : [46.6, 2.4];

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Passage #{passage.id}</h1>
          <p className="page-subtitle">
            {passage.site_name} — {passage.callsign || passage.icao24}
          </p>
        </div>
        <div className="site-actions">
          <Link to={`/aeronefs/${passage.icao24}`} className="button button--secondary">
            Fiche de l'aéronef
          </Link>
          <Link to="/passages" className="button button--secondary">
            Retour au journal
          </Link>
        </div>
      </header>

      <section className="card">
        <dl className="site-meta">
          <div>
            <dt>Statut</dt>
            <dd>{STATUS_LABELS[passage.status]}</dd>
          </div>
          <div>
            <dt>Modèle d'aéronef</dt>
            <dd>{formatAircraft(passage)}</dd>
          </div>
          <div>
            <dt>Immatriculation</dt>
            <dd>{passage.aircraft_registration || "Non renseigné"}</dd>
          </div>
          <div>
            <dt>Début</dt>
            <dd>{formatDateTime(passage.started_at)}</dd>
          </div>
          <div>
            <dt>{passage.status === "INTERRUPTED" ? "Dernière observation" : "Fin"}</dt>
            <dd>{passage.ended_at ? formatDateTime(passage.ended_at) : "—"}</dd>
          </div>
          <div>
            <dt>Durée</dt>
            <dd>{formatDuration(passage.duration_seconds)}</dd>
          </div>
          <div>
            <dt>Distance minimale</dt>
            <dd>
              {passage.min_distance_m !== null ? `${Math.round(passage.min_distance_m)} m` : "—"}
            </dd>
          </div>
          <div>
            <dt>Altitude min / max</dt>
            <dd>
              {passage.min_altitude_m !== null ? Math.round(passage.min_altitude_m) : "—"} /{" "}
              {passage.max_altitude_m !== null ? Math.round(passage.max_altitude_m) : "—"} m
            </dd>
          </div>
          <div>
            <dt>Vitesse moyenne</dt>
            <dd>
              {passage.avg_velocity_mps !== null
                ? `${Math.round(passage.avg_velocity_mps)} m/s`
                : "—"}
            </dd>
          </div>
          <div>
            <dt>Positions</dt>
            <dd>{passage.position_count}</dd>
          </div>
        </dl>
        {(passage.entry_time_estimated || passage.exit_time_estimated) && (
          <p className="field-help">
            {passage.entry_time_estimated ? "Entrée estimée. " : ""}
            {passage.exit_time_estimated ? "Sortie estimée." : ""}
          </p>
        )}
      </section>

      <section className="card" aria-labelledby="trajectory-title">
        <div className="card-header">
          <h2 id="trajectory-title">Trajectoire</h2>
        </div>
        <div className="map-wrapper">
          <MapContainer center={center} zoom={12} className="map" scrollWheelZoom={true}>
            <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} />
            {polyline.length > 1 && (
              <Polyline positions={polyline} pathOptions={{ color: "#477FCE", weight: 3 }} />
            )}
            {positions.length > 0 && (
              <Circle
                center={[positions[0].latitude, positions[0].longitude]}
                radius={50}
                pathOptions={{ color: "#477FCE", fillColor: "#477FCE" }}
              />
            )}
          </MapContainer>
        </div>
        {positions.length === 0 && <p className="card-meta">Aucune position enregistrée.</p>}
      </section>
    </>
  );
}
