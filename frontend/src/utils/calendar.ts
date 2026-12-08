/** Placement des jours d'une année en colonnes de semaines. */

import type { TimelineBucket } from "../api/statistics";
import { bucketDay, bucketLabels } from "./statistics";

export interface CalendarDay {
  /** AAAA-MM-JJ. */
  date: string;
  label: string;
  /** 0 = lundi. */
  row: number;
  column: number;
  /** `null` : ni collecte ni passage, ou jour à venir. */
  value: number | null;
  collectedHours: number;
  future: boolean;
}

export interface Calendar {
  days: CalendarDay[];
  columns: number;
  months: { column: number; label: string }[];
}

function weekdayRow(date: string): number {
  return (new Date(`${date}T00:00:00Z`).getUTCDay() + 6) % 7;
}

/** `buckets` : une tranche par jour, consécutives (évolution regroupée par jour). */
export function calendarDays(buckets: TimelineBucket[], today: string): Calendar {
  const offset = buckets.length ? weekdayRow(bucketDay(buckets[0].start)) : 0;
  const months: Calendar["months"] = [];
  const days = buckets.map((bucket, index): CalendarDay => {
    const date = bucketDay(bucket.start);
    const column = Math.floor((index + offset) / 7);
    if (date.endsWith("-01")) {
      months.push({ column, label: bucketLabels(bucket.start, "year")[0] });
    }
    const future = date > today;
    const unknown = future || (bucket.collected_hours === 0 && bucket.total === 0);
    return {
      date,
      label: bucketLabels(bucket.start, "month")[1],
      row: weekdayRow(date),
      column,
      value: unknown ? null : bucket.total,
      collectedHours: bucket.collected_hours,
      future,
    };
  });
  const columns = days.length ? days[days.length - 1].column + 1 : 0;
  return { days, columns, months };
}
