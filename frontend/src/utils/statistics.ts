/** Périodes calendaires et libellés des statistiques. */

import type { Granularity, ProfilePeriod } from "../api/statistics";

/** Période affichée par l'évolution ; le regroupement en découle. */
export type CalendarView = "day" | "week" | "month" | "year";

/** Regroupement associé à chaque vue : toujours entre 7 et 31 barres. */
export const VIEW_GRANULARITY: Record<CalendarView, Granularity> = {
  day: "hour",
  week: "day",
  month: "day",
  year: "month",
};

/** Vue plus fine ouverte en cliquant sur une barre (aucune sous la vue jour). */
export const DRILL_DOWN: Record<CalendarView, CalendarView | null> = {
  day: null,
  week: "day",
  month: "day",
  year: "month",
};

/** Durée maximale acceptée par l'API pour une période, en jours. */
export const MAX_PERIOD_DAYS = 3660;

const DAY_MS = 86_400_000;

// Fuseau par défaut du backend, qui délimite les jours côté API.
const LOCAL_DAY_FORMATTER = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" });

function parseDay(value: string): Date {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day));
}

function formatDay(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function format(date: Date, options: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat("fr-FR", { ...options, timeZone: "UTC" }).format(date);
}

/** Jour local courant (AAAA-MM-JJ). */
export function todayIso(now: Date = new Date()): string {
  return LOCAL_DAY_FORMATTER.format(now);
}

export function shiftDays(day: string, days: number): string {
  return formatDay(new Date(parseDay(day).getTime() + days * DAY_MS));
}

/** Premier jour de la période de la vue contenant `day`. */
export function periodStart(view: CalendarView, day: string): string {
  const date = parseDay(day);
  if (view === "day") return day;
  if (view === "week") return shiftDays(day, -((date.getUTCDay() + 6) % 7));
  if (view === "month")
    return formatDay(new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), 1)));
  return `${date.getUTCFullYear()}-01-01`;
}

/** Bornes incluses (AAAA-MM-JJ) de la période de la vue contenant `day`. */
export function periodRange(view: CalendarView, day: string): [string, string] {
  const start = periodStart(view, day);
  const date = parseDay(start);
  if (view === "day") return [start, start];
  if (view === "week") return [start, shiftDays(start, 6)];
  if (view === "month") {
    return [start, formatDay(new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 0)))];
  }
  return [start, `${date.getUTCFullYear()}-12-31`];
}

/** Premier jour de la période précédente (-1) ou suivante (+1). */
export function shiftPeriod(view: CalendarView, day: string, direction: -1 | 1): string {
  const start = parseDay(periodStart(view, day));
  if (view === "day") return shiftDays(formatDay(start), direction);
  if (view === "week") return shiftDays(formatDay(start), 7 * direction);
  if (view === "month") {
    return formatDay(
      new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + direction, 1)),
    );
  }
  return `${start.getUTCFullYear() + direction}-01-01`;
}

/** Titre de la période affichée. */
export function periodLabel(view: CalendarView, day: string): string {
  const [from, to] = periodRange(view, day);
  const start = parseDay(from);
  if (view === "day") {
    return format(start, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  }
  if (view === "week") {
    const end = parseDay(to);
    const sameYear = start.getUTCFullYear() === end.getUTCFullYear();
    const startText = format(start, {
      day: "numeric",
      month: "short",
      ...(sameYear ? {} : { year: "numeric" }),
    });
    return `Semaine du ${startText} au ${format(end, { day: "numeric", month: "short", year: "numeric" })}`;
  }
  if (view === "month") return format(start, { month: "long", year: "numeric" });
  return String(start.getUTCFullYear());
}

// --- Libellés des tranches -----------------------------------------------------

/** Heure locale « murale » portée par le début de tranche, sans conversion. */
function wallTime(start: string): Date {
  const [datePart, timePart = "00:00"] = start.split("T");
  const [year, month, day] = datePart.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day, Number(timePart.slice(0, 2))));
}

/** Jour (AAAA-MM-JJ) d'un début de tranche. */
export function bucketDay(start: string): string {
  return start.slice(0, 10);
}

/** Libellés court (axe) et complet (info-bulle, tableau) d'une tranche. */
export function bucketLabels(start: string, view: CalendarView): [string, string] {
  const date = wallTime(start);
  const hour = date.getUTCHours();
  const fullDay = format(date, { weekday: "long", day: "numeric", month: "long" });
  switch (view) {
    case "day":
      return [`${hour} h`, `${hour} h – ${hour + 1} h`];
    case "week":
      return [format(date, { weekday: "short", day: "numeric" }), fullDay];
    case "month":
      return [String(date.getUTCDate()), fullDay];
    case "year":
      return [format(date, { month: "short" }), format(date, { month: "long", year: "numeric" })];
  }
}

const WEEKDAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"];

/** Libellés court et complet d'un créneau de profil. */
export function slotLabels(slot: number, period: ProfilePeriod): [string, string] {
  if (period === "day") return [`${slot} h`, `${slot} h – ${slot + 1} h`];
  if (period === "week") {
    const name = WEEKDAYS[slot - 1] ?? String(slot);
    return [name.slice(0, 3), name];
  }
  const date = new Date(Date.UTC(2026, slot - 1, 1));
  return [format(date, { month: "short" }), format(date, { month: "long" })];
}

/** Nombre décimal lisible (2 décimales au plus). */
export function formatNumber(value: number): string {
  return value.toLocaleString("fr-FR", { maximumFractionDigits: 2 });
}
