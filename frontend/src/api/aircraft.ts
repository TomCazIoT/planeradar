import { apiGet } from "./client";

export interface Aircraft {
  id: number;
  icao24: string;
  callsign: string;
  registration: string;
  aircraft_type: string;
  created_at: string;
  updated_at: string;
}

interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export async function fetchAircraft(search?: string): Promise<Aircraft[]> {
  const params = new URLSearchParams();
  if (search) params.set("search", search);
  params.set("page_size", "100");
  const aircraft: Aircraft[] = [];
  let path: string | null = `/api/aircraft/?${params.toString()}`;
  let pages = 0;

  while (path && pages < 20) {
    const page: PaginatedResponse<Aircraft> = await apiGet<PaginatedResponse<Aircraft>>(path);
    aircraft.push(...page.results);
    path = page.next
      ? new URL(page.next, window.location.origin).pathname +
        new URL(page.next, window.location.origin).search
      : null;
    pages += 1;
  }

  return aircraft;
}
