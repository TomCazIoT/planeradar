import type { MouseEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import type { Passage } from "../api/passages";
import { formatAltitude, formatDateTime, formatDuration } from "../utils/format";
import AircraftLink from "./AircraftLink";
import StatusBadge from "./StatusBadge";

const STATUS: Record<
  Passage["status"],
  { label: string; tone: "positive" | "warning" | "neutral" }
> = {
  OPEN: { label: "En cours", tone: "positive" },
  CLOSED: { label: "Clôturé", tone: "neutral" },
  INTERRUPTED: { label: "Interrompu", tone: "warning" },
};

interface PassageTableProps {
  passages: Passage[];
  /** Identifiant du titre qui nomme le tableau. */
  labelledBy: string;
  busy?: boolean;
}

/** Liste compacte de passages : une ligne par passage, cliquable vers sa fiche. */
export default function PassageTable({ passages, labelledBy, busy = false }: PassageTableProps) {
  const navigate = useNavigate();

  function openPassage(event: MouseEvent<HTMLTableRowElement>, id: number) {
    // Le lien de la ligne gère déjà sa propre navigation.
    if ((event.target as HTMLElement).closest("a")) return;
    navigate(`/passages/${id}`);
  }

  return (
    <div className="table-wrapper">
      <table className="data-table" aria-labelledby={labelledBy} aria-busy={busy}>
        <thead>
          <tr>
            <th scope="col">Début</th>
            <th scope="col">Site</th>
            <th scope="col">Aéronef</th>
            <th scope="col" className="numeric">
              Alt. min.
            </th>
            <th scope="col" className="numeric">
              Durée
            </th>
            <th scope="col">Statut</th>
          </tr>
        </thead>
        <tbody>
          {passages.map((passage) => {
            const status = STATUS[passage.status];
            return (
              <tr
                key={passage.id}
                className="data-table-row--link"
                onClick={(event) => openPassage(event, passage.id)}
              >
                <td className="tabular nowrap">
                  {formatDateTime(passage.started_at)}
                  {passage.entry_time_estimated && <span className="cell-secondary">Estimée</span>}
                </td>
                <td>{passage.site_name}</td>
                <td>
                  <Link to={`/passages/${passage.id}`} className="row-link">
                    {passage.callsign || passage.icao24}
                  </Link>
                  <AircraftLink icao24={passage.icao24}>
                    {passage.callsign ? passage.icao24 : "Fiche aéronef"}
                  </AircraftLink>
                </td>
                <td className="numeric">{formatAltitude(passage.min_altitude_m)}</td>
                <td className="numeric">{formatDuration(passage.duration_seconds)}</td>
                <td>
                  <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
