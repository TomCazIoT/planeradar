import { useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import type {
  ProfilePeriod,
  ProfileStatistics,
  StatisticsFilters,
  TimelineStatistics,
} from "../api/statistics";
import ChoiceGroup from "../components/ChoiceGroup";
import PeriodNavigator from "../components/PeriodNavigator";
import StackedBarChart, { type ChartBar } from "../components/StackedBarChart";
import WeekHeatmap from "../components/WeekHeatmap";
import YearCalendar from "../components/YearCalendar";
import { displayedData } from "../hooks/useAbortableRequest";
import { useSites } from "../hooks/useSites";
import {
  useHeatmapStatistics,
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
  slotLabels,
  todayIso,
  type CalendarView,
} from "../utils/statistics";
import { toSeries } from "../utils/categories";

const VIEWS: { value: CalendarView; label: string }[] = [
  { value: "day", label: "Jour" },
  { value: "week", label: "Semaine" },
  { value: "month", label: "Mois" },
  { value: "year", label: "Année" },
];

/** En-tête de la colonne de tranche dans le tableau de données. */
const BUCKET_HEADERS: Record<CalendarView, string> = {
  day: "Heure",
  week: "Jour",
  month: "Jour",
  year: "Mois",
};

/** Profils en barres, et la carte de chaleur qui croise jour et heure. */
type ProfileView = ProfilePeriod | "heatmap";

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

const PROFILE_VIEWS: { value: ProfileView; label: string }[] = [
  ...PROFILE_PERIODS,
  { value: "heatmap", label: "Jour × heure" },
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

function hoursLabel(hours: number): string {
  return `${formatNumber(hours)} h de collecte`;
}

function plural(count: number, word: string): string {
  return `${count} ${word}${count > 1 ? "s" : ""}`;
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
  onOpenJournal,
}: {
  data: TimelineStatistics;
  view: CalendarView;
  title: string;
  /** Instant de référence (ms) : les tranches postérieures sont « à venir ». */
  now: number;
  onOpen: (day: string) => void;
  /** Vue jour : ouvre le journal sur l'heure cliquée. */
  onOpenJournal: (day: string, hour: number) => void;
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
      clickable: drillDown !== null || bucket.total > 0,
      note: hoursLabel(bucket.collected_hours),
    };
  });

  return (
    <>
      <p className="muted chart-caption">
        {plural(total, "passage")} · {hoursLabel(collectedHours)} sur la période. Catégorie déduite
        du code type quand la base OpenSky ne donne pas la classe.
      </p>
      <StackedBarChart
        title={title}
        series={toSeries(data.categories)}
        bars={bars}
        valueLabel="Passages"
        bucketLabel={BUCKET_HEADERS[view]}
        integer
        onBarClick={(index) => {
          const { start } = data.buckets[index];
          if (drillDown) onOpen(bucketDay(start));
          // Début de tranche en heure locale : « AAAA-MM-JJTHH:… ».
          else onOpenJournal(bucketDay(start), Number(start.slice(11, 13)));
        }}
        clickHint={
          drillDown === null
            ? "Cliquer pour voir le journal"
            : drillDown === "month"
              ? "Cliquer pour voir le mois"
              : "Cliquer pour voir le jour"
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

/** Période mémorisée dans l'URL, pour la retrouver au retour du journal. */
function periodFromUrl(params: URLSearchParams) {
  const view = VIEWS.find((item) => item.value === params.get("vue"))?.value;
  const day = params.get("jour");
  const site = Number(params.get("site"));
  return {
    view,
    day: day && /^\d{4}-\d{2}-\d{2}$/.test(day) && !Number.isNaN(Date.parse(day)) ? day : null,
    siteId: Number.isInteger(site) && site > 0 ? site : null,
  };
}

export default function StatisticsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [initial] = useState(() => periodFromUrl(searchParams));
  const { state: sitesState } = useSites();
  const sites = sitesState.status === "ready" ? sitesState.sites : [];

  // Instant figé au chargement de la page, comme le jour courant.
  const [now] = useState(() => Date.now());
  const [today] = useState(() => todayIso(new Date(now)));
  const [siteId, setSiteId] = useState<number | null>(initial.siteId);
  const [view, setView] = useState<CalendarView>(initial.view ?? "month");
  const [anchor, setAnchor] = useState(initial.day ?? today);
  const [profileView, setProfileView] = useState<ProfileView>("week");
  const timelineRef = useRef<HTMLElement>(null);
  const [profileRange, setProfileRange] = useState<ProfileRange>("all");

  const [dateFrom, dateTo] = periodRange(view, anchor);
  const timeline = useTimelineStatistics({ dateFrom, dateTo, siteId }, VIEW_GRANULARITY[view]);
  const profileFilters: StatisticsFilters = {
    dateFrom: shiftDays(today, 1 - PROFILE_RANGE_DAYS[profileRange]),
    dateTo: today,
    siteId,
  };
  const showHeatmap = profileView === "heatmap";
  const profile = useProfileStatistics(profileFilters, showHeatmap ? null : profileView);
  const heatmap = useHeatmapStatistics(showHeatmap ? profileFilters : null);
  const heatmapData = displayedData(heatmap);
  const timelineData = displayedData(timeline);
  const profileData = displayedData(profile);

  const currentLabel = periodLabel(view, anchor);
  const isCurrentPeriod = dateFrom <= today && today <= dateTo;

  /** Affiche la période `nextView` contenant `day`. */
  function openPeriod(nextView: CalendarView, day: string) {
    setView(nextView);
    setAnchor(periodStart(nextView, day));
  }

  /** Depuis le calendrier : affiche le jour dans l'évolution et y ramène la page. */
  function openCalendarDay(day: string) {
    openPeriod("day", day);
    timelineRef.current?.focus();
  }

  function openJournal(day: string, hour: number) {
    const site: Record<string, string> = siteId === null ? {} : { site: String(siteId) };
    // L'entrée courante de l'historique retient la période : « Précédent » y revient.
    navigate(
      { search: `?${new URLSearchParams({ vue: view, jour: day, ...site })}` },
      { replace: true },
    );
    const filters = new URLSearchParams({
      date_from: day,
      date_to: day,
      hour: String(hour),
      ...site,
    });
    navigate(`/passages?${filters}`);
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

      <section
        className="card"
        aria-labelledby="statistics-timeline-title"
        ref={timelineRef}
        tabIndex={-1}
      >
        <div className="card-header">
          <h2 id="statistics-timeline-title">Évolution des passages</h2>
          <ChoiceGroup
            label="Période affichée"
            options={VIEWS}
            value={view}
            onChange={(nextView) => openPeriod(nextView, isCurrentPeriod ? today : anchor)}
          />
        </div>

        <PeriodNavigator view={view} anchor={anchor} today={today} onAnchorChange={setAnchor} />

        <RequestStatus state={timeline} label="de l'évolution" />
        {timelineData && (
          <div aria-busy={timeline.status === "loading"} className="statistics-result">
            <TimelineChart
              data={timelineData}
              view={view}
              now={now}
              title={`Nombre de passages, ${currentLabel}`}
              onOpenJournal={openJournal}
              onOpen={(day) => {
                const nextView = DRILL_DOWN[view];
                if (nextView) openPeriod(nextView, day);
              }}
            />
          </div>
        )}
      </section>

      <YearCalendar siteId={siteId} today={today} onOpenDay={openCalendarDay} />

      <section className="card" aria-labelledby="statistics-profile-title">
        <div className="card-header">
          <h2 id="statistics-profile-title">Profils moyens</h2>
          <ChoiceGroup
            label="Profil"
            options={PROFILE_VIEWS}
            value={profileView}
            onChange={setProfileView}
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
        {showHeatmap ? (
          <RequestStatus state={heatmap} label="des moyennes" />
        ) : (
          <RequestStatus state={profile} label="des moyennes" />
        )}
        {!showHeatmap && profileData && (
          <div aria-busy={profile.status === "loading"} className="statistics-result">
            <ProfileChart data={profileData} />
          </div>
        )}
        {showHeatmap && heatmapData && (
          <div aria-busy={heatmap.status === "loading"} className="statistics-result">
            <WeekHeatmap data={heatmapData} />
          </div>
        )}
      </section>
    </>
  );
}
