import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import AircraftPage from "./AircraftPage";

const AIRCRAFT = {
  icao24: "abc123",
  callsign: "AFR123",
  registration: "F-TEST",
  manufacturer: "",
  model: "",
  aircraft_type: "A21N",
  category: { key: "jet", label: "Jet", inferred: true },
};

function jsonResponse(payload: unknown, status = 200): Response {
  return { ok: status < 300, status, json: async () => payload } as Response;
}

function renderAt(path: string, aircraft: Response = jsonResponse(AIRCRAFT)) {
  const fetchMock = vi.fn(async (url: string) =>
    url.includes("/passages/") ? jsonResponse({ count: 0, results: [] }) : aircraft,
  );
  vi.stubGlobal("fetch", fetchMock);
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/aeronefs/:icao24" element={<AircraftPage />} />
      </Routes>
    </MemoryRouter>,
  );
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("AircraftPage", () => {
  it("affiche la fiche, signale la catégorie déduite et les valeurs absentes", async () => {
    renderAt("/aeronefs/ABC123");

    expect(await screen.findByRole("heading", { name: "Aéronef F-TEST" })).toBeInTheDocument();
    expect(screen.getByText("Jet (déduite du code type)")).toBeInTheDocument();
    expect(screen.getAllByText("Indisponible")).toHaveLength(2);
    expect(
      await screen.findByText("Aucun passage enregistré pour cet aéronef."),
    ).toBeInTheDocument();
  });

  it("signale un aéronef inconnu", async () => {
    renderAt("/aeronefs/ffffff", jsonResponse({ detail: "Aéronef introuvable." }, 404));

    expect(await screen.findByRole("alert")).toHaveTextContent("Aéronef introuvable.");
  });

  it("n'interroge pas l'API pour un identifiant invalide", () => {
    const fetchMock = renderAt("/aeronefs/nimporte");

    expect(screen.getByRole("alert")).toHaveTextContent("ICAO24 invalide");
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
