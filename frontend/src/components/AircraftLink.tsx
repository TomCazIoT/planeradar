import { Link } from "react-router-dom";

/** Lien vers la fiche d'un aéronef, à côté du lien vers un passage. */
export default function AircraftLink({ icao24, children }: { icao24: string; children: string }) {
  return (
    <Link
      to={`/aeronefs/${icao24}`}
      className="cell-secondary aircraft-link tabular"
      aria-label={`Fiche de l'aéronef ${icao24}`}
    >
      {children}
    </Link>
  );
}
