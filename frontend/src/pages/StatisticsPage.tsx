import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";

import type {
  AircraftCategoryKey,
  CategoryInfo,
  ProfilePeriod,
  ProfileStatistics,
  StatisticsFilters,
  TimelineStatistics,
} from "../api/statistics";
import StackedBarChart, { type ChartBar, type ChartSeries } from "../components/StackedBarChart";
import { useSites } from "../hooks/useSites";
import {
  useProfileStatistics,
  useTimelineStatistics,
  type StatisticsState,
} from "../hooks/useStatistics";
import {
  DRILL_DOWN,
  MAX_PERIOD_DAYS,
  VIEW_GRANULARITY,
  bucketDay,
  bucketLabels,
  formatNumber,
  periodLabel,
  periodRange,
  periodStart,
  shiftDays,
  shiftPeriod,
  slotLabels,
  todayIso,
  type CalendarView,
} from "../utils/statistics";

/** Couleurs fixes par catégorie (palette validée, voir index.css). */
const CATEGORY_COLORS: Record<AircraftCategoryKey, string> = {
  jet: "var(--chart-jet)",
  turboprop: "var(--chart-turboprop)",
  piston: "var(--chart-piston)",
  helicopter: "var(--chart-helicopter)",
  other: "var(--chart-other)",
  unknown: "var(--chart-unknown)",
};

const VIEWS: { value: CalendarView; label: string }[] = [
  { value: "day", label: "Jour" },
  { value: "week", label: "Semaine" },
  { value: "month", label: "Mois" },
  { value: "year", label: "Année" },
];

/** Bouton de retour à la période en cours. */
const CURRENT_PERIOD_LABELS: Record<CalendarView, string> = {
  day: "Aujourd'hui",
  week: "Cette semaine",
  month: "Ce mois-ci",
  year: "Cette année",
};

/** En-tête de la colonne de tranche dans le tableau de données. */
const BUCKET_HEADERS: Record<CalendarView, string> = {
  day: "Heure",
  week: "Jour",
  month: "Jour",
  year: "Mois",
};

const PROFILE_PERIODS: { value: ProfilePeriod; label: string; description: string }[] = [
  {
    value: "day",
    label: "Journée type",
    description: "Nombre moyen de passages par heure, pour chaque heure de la journée.",
  },
  {
    value: "week",
    label: "Semaine type",
    description: "Nombre moyen de passages par jour, pour chaque jour de la semaine.",
  },
  {
    value: "year",
    label: "Année type",
    description: "Nombre moyen de passages par jour, pour chaque mois.",
  },
];

type ProfileRange = "30d" | "12m" | "all";

const PROFILE_RANGES: { value: ProfileRange; label: string }[] = [
  { value: "30d", label: "30 derniers jours" },
  { value: "12m", label: "12 derniers mois" },
  { value: "all", label: "Tout l'historique" },
];

/** Nombre de jours couverts par chaque choix ; l'historique est borné par l'API. */
const PROFILE_RANGE_DAYS: Record<ProfileRange, number> = {
  "30d": 30,
  "12m": 365,
  all: MAX_PERIOD_DAYS,
};

function toSeries(categories: CategoryInfo[]): ChartSeries[] {
  return categories.map((category) => ({
    key: category.key,
    label: category.label,
    color: CATEGORY_COLORS[category.key] ?? CATEGORY_COLORS.unknown,
  }));
}

function hoursLabel(hours: number): string {
  return `${formatNumber(hours)} h de collecte`;
}

function plural(count: number, word: string): string {
  return `${count} ${word}${count > 1 ? "s" : ""}`;
}

function ChoiceGroup<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div className="quick-values" role="group" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className={`chip${option.value === value ? " chip--selected" : ""}`}
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

/** Données à afficher : réponse courante, ou précédente pendant un rechargement. */
function displayed<T>(state: StatisticsState<T>): T | null {
  if (state.status === "ready") return state.data;
  if (state.status === "loading") return state.previous;
  return null;
}

function RequestStatus<T>({ state, label }: { state: StatisticsState<T>; label: string }) {
  if (state.status === "error") {
    return (
      <div className="alert alert--error" role="alert">
        <p>{state.message}</p>
      </div>
    );
  }
  if (state.status === "loading" && state.previous === null) {
    return <p className="muted">Chargement {label}...</p>;
  }
  return null;
}

function TimelineChart({
  data,
  view,
  title,
  now,
  onOpen,
}: {
  data: TimelineStatistics;
  view: CalendarView;
  title: string;
  /** Instant de référence (ms) : les tranches postérieures sont « à venir ». */
  now: number;
  onOpen: (day: string) => void;
}) {
  const collectedHours = data.buckets.reduce((sum, bucket) => sum + bucket.collected_hours, 0);
  const total = data.buckets.reduce((sum, bucket) => sum + bucket.total, 0);
  if (collectedHours === 0 && total === 0) {
    return <p className="empty-state">Aucune collecte réussie sur cette période.</p>;
  }

  const drillDown = DRILL_DOWN[view];
  const bars: ChartBar[] = data.buckets.map((bucket) => {
    const [label, detailLabel] = bucketLabels(bucket.start, view);
    const future = Date.parse(bucket.start) > now;
    const uncollected = bucket.collected_hours === 0 && bucket.total === 0;
    return {
      key: bucket.start,
      label,
      detailLabel,
      values: bucket.counts,
      total: future || uncollected ? null : bucket.total,
      future,
      note: hoursLabel(bucket.collected_hours),
    };
  });

  return (
    <>
      <p className="muted chart-caption">
        {plural(total, "passage")} · {hoursLabel(collectedHours)} sur la période.
      </p>
      <StackedBarChart
        title={title}
        series={toSeries(data.categories)}
        bars={bars}
        valueLabel="Passages"
        bucketLabel={BUCKET_HEADERS[view]}
        integer
        onBarClick={drillDown ? (index) => onOpen(bucketDay(data.buckets[index].start)) : undefined}
        clickHint={
          drillDown === "month" ? "Cliquer pour voir le mois" : "Cliquer pour voir le jour"
        }
      />
    </>
  );
}

function ProfileChart({ data }: { data: ProfileStatistics }) {
  if (data.collected_hours === 0) {
    return (
      <p className="empty-state">
        Aucune collecte réussie sur cette période : moyenne indisponible.
      </p>
    );
  }

  const bars: ChartBar[] = data.slots.map((slot) => {
    const [label, detailLabel] = slotLabels(slot.slot, data.period);
    return {
      key: String(slot.slot),
      label,
      detailLabel,
      values: slot.averages,
      total: slot.average,
      note: `${plural(slot.total, "passage")} · ${hoursLabel(slot.collected_hours)}`,
    };
  });

  return (
    <>
      <p className="muted chart-caption">
        {PROFILE_PERIODS.find((item) => item.value === data.period)?.description} Calculé sur{" "}
        {formatNumber(data.collected_hours)} h de collecte réussie.
        {data.unit === "per_day" &&
          " Estimation : un jour partiellement collecté est extrapolé à 24 h."}
      </p>
      <StackedBarChart
        title="Nombre moyen de passages"
        series={toSeries(data.categories)}
        bars={bars}
        valueLabel={data.unit === "per_hour" ? "Moyenne par heure" : "Moyenne par jour"}
        bucketLabel="Créneau"
      />
    </>
  );
}

export default function StatisticsPage() {
  const { state: sitesState } = useSites();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];

  // Instant figé au chargement de la page, comme le jour courant.
  const [now] = useState(() => Date.now());
  const [today] = useState(() => todayIso(new Date(now)));
  const [siteId, setSiteId] = useState<number | null>(null);
  const [view, setView] = useState<CalendarView>("month");
  const [anchor, setAnchor] = useState(today);
  const [profilePeriod, setProfilePeriod] = useState<ProfilePeriod>("week");
  const [profileRange, setProfileRange] = useState<ProfileRange>("all");

  const [dateFrom, dateTo] = periodRange(view, anchor);
  const timeline = useTimelineStatistics({ dateFrom, dateTo, siteId }, VIEW_GRANULARITY[view]);
  const profileFilters: StatisticsFilters = {
    dateFrom: shiftDays(today, 1 - PROFILE_RANGE_DAYS[profileRange]),
    dateTo: today,
    siteId,
  };
  const profile = useProfileStatistics(profileFilters, profilePeriod);
  const timelineData = displayed(timeline);
  const profileData = displayed(profile);

  const currentLabel = periodLabel(view, anchor);
  const isCurrentPeriod = dateFrom <= today && today <= dateTo;
  const nextStart = shiftPeriod(view, anchor, 1);

  /** Affiche la période `nextView` contenant `day`. */
  function openPeriod(nextView: CalendarView, day: string) {
    setView(nextView);
    setAnchor(periodStart(nextView, day));
  }

  return (
    <>
      <header className="page-header statistics-header">
        <div>
          <h1>Statistiques</h1>
          <p className="page-subtitle">
            Rythme des passages observés autour de vos sites, par catégorie d'aéronef.
          </p>
        </div>
        <div className="field statistics-site">
          <label htmlFor="statistics-site">Site</label>
          <select
            id="statistics-site"
            value={siteId ?? ""}
            onChange={(event) => setSiteId(event.target.value ? Number(event.target.value) : null)}
          >
            <option value="">Tous les sites</option>
            {sites.map((site) => (
              <option key={site.id} value={site.id}>
                {site.name}
              </option>
            ))}
          </select>
          {siteId === null && (
            <span className="field-help">Un aéronef vu par deux sites compte deux passages.</span>
          )}
        </div>
      </header>

      <section className="card" aria-labelledby="statistics-timeline-title">
        <div className="card-header">
          <h2 id="statistics-timeline-title">Évolution des passages</h2>
          <ChoiceGroup
            label="Période affichée"
            options={VIEWS}
            value={view}
            onChange={(nextView) => openPeriod(nextView, isCurrentPeriod ? today : anchor)}
          />
        </div>

        <div className="period-nav">
          <button
            type="button"
            className="button button--secondary period-nav-arrow"
            aria-label="Période précédente"
            onClick={() => setAnchor(shiftPeriod(view, anchor, -1))}
          >
            <ChevronLeft size={18} aria-hidden />
          </button>
          <h3 className="period-nav-label" aria-live="polite">
            {currentLabel}
          </h3>
          <button
            type="button"
            className="button button--secondary period-nav-arrow"
            aria-label="Période suivante"
            disabled={nextStart > today}
            onClick={() => setAnchor(nextStart)}
          >
            <ChevronRight size={18} aria-hidden />
          </button>
          {!isCurrentPeriod && (
            <button
              type="button"
              className="button button--secondary period-nav-today"
              onClick={() => setAnchor(today)}
            >
              {CURRENT_PERIOD_LABELS[view]}
            </button>
          )}
        </div>

        <RequestStatus state={timeline} label="de l'évolution" />
        {timelineData && (
          <div aria-busy={timeline.status === "loading"} className="statistics-result">
            <TimelineChart
              data={timelineData}
              view={view}
              now={now}
              title={`Nombre de passages, ${currentLabel}`}
              onOpen={(day) => {
                const nextView = DRILL_DOWN[view];
                if (nextView) openPeriod(nextView, day);
              }}
            />
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="statistics-profile-title">
        <div className="card-header">
          <h2 id="statistics-profile-title">Profils moyens</h2>
          <ChoiceGroup
            label="Profil"
            options={PROFILE_PERIODS}
            value={profilePeriod}
            onChange={setProfilePeriod}
          />
        </div>
        <div className="profile-range">
          <span className="muted">Calculé sur</span>
          <ChoiceGroup
            label="Période de calcul des moyennes"
            options={PROFILE_RANGES}
            value={profileRange}
            onChange={setProfileRange}
          />
        </div>
        <RequestStatus state={profile} label="des moyennes" />
        {profileData && (
          <div aria-busy={profile.status === "loading"} className="statistics-result">
            <ProfileChart data={profileData} />
          </div>
        )}
      </section>
    </>
  );
}
