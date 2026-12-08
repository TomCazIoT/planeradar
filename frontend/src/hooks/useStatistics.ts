import {
  fetchHeatmap,
  fetchProfile,
  fetchTimeline,
  type Granularity,
  type HeatmapStatistics,
  type ProfilePeriod,
  type ProfileStatistics,
  type StatisticsFilters,
  type TimelineStatistics,
} from "../api/statistics";
import { useAbortableRequest, type RequestState } from "./useAbortableRequest";

export type StatisticsState<T> = RequestState<T>;

export function useTimelineStatistics(
  filters: StatisticsFilters,
  granularity: Granularity | null,
): StatisticsState<TimelineStatistics> {
  return useAbortableRequest(
    granularity === null ? null : (signal) => fetchTimeline(filters, granularity, signal),
    JSON.stringify([filters, granularity]),
  );
}

export function useProfileStatistics(
  filters: StatisticsFilters,
  period: ProfilePeriod | null,
): StatisticsState<ProfileStatistics> {
  return useAbortableRequest(
    period === null ? null : (signal) => fetchProfile(filters, period, signal),
    JSON.stringify([filters, period]),
  );
}

export function useHeatmapStatistics(
  filters: StatisticsFilters | null,
): StatisticsState<HeatmapStatistics> {
  return useAbortableRequest(
    filters === null ? null : (signal) => fetchHeatmap(filters, signal),
    JSON.stringify(filters),
  );
}
