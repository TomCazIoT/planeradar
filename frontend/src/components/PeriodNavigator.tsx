import { ChevronLeft, ChevronRight } from "lucide-react";

import { periodLabel, periodRange, shiftPeriod, type CalendarView } from "../utils/statistics";

/** Bouton de retour à la période en cours. */
const CURRENT_PERIOD_LABELS: Record<CalendarView, string> = {
  day: "Aujourd'hui",
  week: "Cette semaine",
  month: "Ce mois-ci",
  year: "Cette année",
};

interface PeriodNavigatorProps {
  view: CalendarView;
  /** Un jour quelconque de la période affichée (AAAA-MM-JJ). */
  anchor: string;
  /** Jour local courant : on ne navigue pas au-delà. */
  today: string;
  onAnchorChange: (anchor: string) => void;
}

/** Période affichée, avec navigation ◀ ▶ et retour à la période en cours. */
export default function PeriodNavigator({
  view,
  anchor,
  today,
  onAnchorChange,
}: PeriodNavigatorProps) {
  const [dateFrom, dateTo] = periodRange(view, anchor);
  const isCurrentPeriod = dateFrom <= today && today <= dateTo;
  const nextStart = shiftPeriod(view, anchor, 1);

  return (
    <div className="period-nav">
      <button
        type="button"
        className="button button--secondary period-nav-arrow"
        aria-label="Période précédente"
        onClick={() => onAnchorChange(shiftPeriod(view, anchor, -1))}
      >
        <ChevronLeft size={18} aria-hidden />
      </button>
      <h3 className="period-nav-label" aria-live="polite">
        {periodLabel(view, anchor)}
      </h3>
      <button
        type="button"
        className="button button--secondary period-nav-arrow"
        aria-label="Période suivante"
        disabled={nextStart > today}
        onClick={() => onAnchorChange(nextStart)}
      >
        <ChevronRight size={18} aria-hidden />
      </button>
      {!isCurrentPeriod && (
        <button
          type="button"
          className="button button--secondary period-nav-today"
          onClick={() => onAnchorChange(today)}
        >
          {CURRENT_PERIOD_LABELS[view]}
        </button>
      )}
    </div>
  );
}
