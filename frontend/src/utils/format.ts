/** Fonctions de formatage partagées pour l'affichage des passages. */

const UNAVAILABLE = "—";

/** Date et heure locales, à la minute (ex. « 02/12/2026 08:35 »). */
export function formatDateTime(value: string): string {
  return new Date(value).toLocaleString("fr-FR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Durée lisible à partir d'un nombre de secondes ; `null` : indisponible. */
export function formatDuration(seconds: number | null): string {
  if (seconds === null || seconds < 0) return UNAVAILABLE;
  const total = Math.round(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const rest = total % 60;
  if (hours > 0) return `${hours} h ${String(minutes).padStart(2, "0")} min`;
  if (minutes > 0) return `${minutes} min ${rest} s`;
  return `${rest} s`;
}

/** Altitude en mètres arrondie au mètre ; `null` : indisponible. */
export function formatAltitude(meters: number | null): string {
  if (meters === null) return UNAVAILABLE;
  return `${Math.round(meters).toLocaleString("fr-FR")} m`;
}
