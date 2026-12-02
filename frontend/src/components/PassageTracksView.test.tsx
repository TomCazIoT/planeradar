import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { PassageTrack } from "../api/tracks";
import PassagesPage from "../pages/PassagesPage";

vi.mock("./TracksMap", () => ({
  default: ({ tracks }: { tracks: PassageTrack[] }) => (
    <ul data-testid="tracks-map">
      {tracks.map((track) => (
        <li key={track.passage_id}>{track.callsign}</li>
      ))}
    </ul>
  ),
}));

const POINT = {
  latitude: 44.8,
  longitude: -0.59,
  observed_at: "2026-12-01T10:00:00+01:00",
  interpolated: false,
};

function track(id: number, callsign: string, category: string, points = [POINT, POINT]) {
  return {
    passage_id: id,
    icao24: `00000${id}`,
    callsign,
    category,
    status: "CLOSED",
    started_at: "2026-12-01T10:00:00+01:00",
    ended_at: "2026-12-01T10:02:00+01:00",
    points,
  };
}

function jsonResponse(payload: unknown, status = 200): Response {
  return { ok: status < 300, status, json: async () => payload } as Response;
}

const SITES = [
  { id: 2, name: "Ancien", is_active: false, archived_at: "2026-01-01T00:00:00Z" },
  { id: 1, name: "Domicile", is_active: true, archived_at: null },
];

function stubApi(tracksPayload: Record<string, unknown> = {}) {
  const fetchMock = vi.fn(async (url: string) => {
    if (url.startsWith("/api/sites/") && url.includes("/tracks/")) {
      return jsonResponse({
        site: { id: 1, name: "Domicile", latitude: 44.8, longitude: -0.59, radius_m: 2000 },
        timezone: "Europe/Paris",
        categories: [
          { key: "jet", label: "Jet" },
          { key: "helicopter", label: "Hélicoptère" },
        ],
        passage_count: 3,
        truncated: false,
        tracks: [
          track(1, "AFR1", "jet"),
          track(2, "SAMU31", "helicopter"),
          track(3, "NOPOS", "jet", []),
        ],
        ...tracksPayload,
      });
    }
    if (url.startsWith("/api/sites/")) {
      return jsonResponse({ count: 2, next: null, previous: null, results: SITES });
    }
    return jsonResponse({ count: 0, next: null, previous: null, results: [] });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderMapView() {
  render(
    <MemoryRouter initialEntries={["/passages?vue=carte"]}>
      <PassagesPage />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  // Mercredi 2 décembre 2026.
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-02T10:00:00Z"));
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("PassageTracksView", () => {
  it("charge la semaine en cours du premier site actif", async () => {
    const fetchMock = stubApi();

    renderMapView();

    expect(await screen.findByTestId("tracks-map")).toHaveTextContent("AFR1SAMU31");
    expect(screen.getByText(/3 passages · 1 sans position exploitable/)).toBeInTheDocument();
    const urls = fetchMock.mock.calls.map(([url]) => url);
    expect(urls).toContain("/api/sites/1/tracks/?date_from=2026-11-30&date_to=2026-12-06");
    expect(screen.getByRole("button", { name: "Carte" })).toHaveAttribute("aria-pressed", "true");
  });

  it("masque une catégorie depuis la légende", async () => {
    stubApi();
    renderMapView();
    await screen.findByTestId("tracks-map");

    fireEvent.click(screen.getByRole("button", { name: /Hélicoptère/ }));

    expect(screen.getByTestId("tracks-map")).toHaveTextContent("AFR1");
    expect(screen.getByTestId("tracks-map")).not.toHaveTextContent("SAMU31");
    expect(screen.getByRole("button", { name: /Hélicoptère/ })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("change de période et de site", async () => {
    const fetchMock = stubApi();
    renderMapView();
    await screen.findByTestId("tracks-map");

    fireEvent.click(screen.getByRole("button", { name: "Jour" }));
    fireEvent.click(screen.getByRole("button", { name: "Période précédente" }));
    fireEvent.change(screen.getByLabelText("Site"), { target: { value: "2" } });

    await waitFor(() =>
      expect(fetchMock.mock.calls.map(([url]) => url)).toContain(
        "/api/sites/2/tracks/?date_from=2026-12-01&date_to=2026-12-01",
      ),
    );
  });

  it("signale une liste tronquée", async () => {
    stubApi({ truncated: true, passage_count: 900 });
    renderMapView();

    expect(await screen.findByRole("status")).toHaveTextContent("Seuls les 3 premiers passages");
  });

  it("propose la vue année en mode densité", async () => {
    const fetchMock = stubApi();
    renderMapView();
    await screen.findByTestId("tracks-map");

    fireEvent.click(screen.getByRole("button", { name: "Année" }));

    await waitFor(() =>
      expect(fetchMock.mock.calls.map(([url]) => url)).toContain(
        "/api/sites/1/tracks/?date_from=2026-01-01&date_to=2026-12-31",
      ),
    );
    expect(await screen.findByText(/Vue dense/)).toBeInTheDocument();
  });
});
