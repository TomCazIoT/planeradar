import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import PassageDetailPage from "./PassageDetailPage";

const PASSAGE = {
  id: 7,
  site_name: "Maison",
  icao24: "abc123",
  callsign: "AFR123",
  started_at: "2026-11-27T10:00:00+00:00",
  ended_at: null,
  status: "OPEN",
  duration_seconds: null,
  min_distance_m: null,
  min_altitude_m: null,
  max_altitude_m: null,
  avg_velocity_mps: null,
  entry_heading: null,
  exit_heading: null,
  position_count: 0,
  positions: [],
};

function renderWith(aircraft: Record<string, string>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => ({
      ok: true,
      status: 200,
      json: async () => (url.endsWith("/positions/") ? [] : { ...PASSAGE, ...aircraft }),
    })),
  );
  render(
    <MemoryRouter initialEntries={["/passages/7"]}>
      <Routes>
        <Route path="/passages/:id" element={<PassageDetailPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("PassageDetailPage", () => {
  it("affiche le constructeur, le modèle et l'immatriculation", async () => {
    renderWith({
      aircraft_manufacturer: "Robin",
      aircraft_model: "DR.400",
      aircraft_registration: "F-GGJH",
    });

    expect(await screen.findByText("Robin — DR.400")).toBeInTheDocument();
    expect(screen.getByText("F-GGJH")).toBeInTheDocument();
  });

  it("affiche le code type quand le modèle est absent", async () => {
    renderWith({ aircraft_model: "", aircraft_type: "DR40" });

    expect(await screen.findByText("Type DR40")).toBeInTheDocument();
  });
});
