import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";

import type { Passage } from "../api/passages";
import PassageTable from "./PassageTable";

const BASE: Passage = {
  id: 7,
  site_id: 1,
  site_name: "Domicile",
  icao24: "abc123",
  callsign: "AFR123",
  started_at: "2026-12-02T08:35:05+00:00",
  ended_at: "2026-12-02T08:37:10+00:00",
  status: "CLOSED",
  entry_time_estimated: false,
  exit_time_estimated: false,
  min_distance_m: 900,
  min_altitude_m: 1234.4,
  max_altitude_m: 2000,
  avg_velocity_mps: 120,
  entry_heading: 90,
  exit_heading: 92,
  position_count: 5,
  duration_seconds: 125,
};

function renderTable(passages: Passage[]) {
  render(
    <MemoryRouter initialEntries={["/"]}>
      <h2 id="title">Derniers passages</h2>
      <Routes>
        <Route path="/" element={<PassageTable passages={passages} labelledBy="title" />} />
        <Route path="/passages/:id" element={<p>Fiche du passage</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("PassageTable", () => {
  it("affiche une ligne par passage avec les colonnes principales", () => {
    renderTable([BASE, { ...BASE, id: 8, callsign: "", icao24: "def456", status: "OPEN" }]);

    const table = screen.getByRole("table", { name: "Derniers passages" });
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(3);

    const first = rows[1];
    expect(within(first).getByRole("link", { name: "AFR123" })).toHaveAttribute(
      "href",
      "/passages/7",
    );
    expect(first).toHaveTextContent("abc123");
    expect(within(first).getByRole("link", { name: "Fiche de l'aéronef abc123" })).toHaveAttribute(
      "href",
      "/aeronefs/abc123",
    );
    expect(first).toHaveTextContent("Domicile");
    expect(first).toHaveTextContent(/1\s?234 m/);
    expect(first).toHaveTextContent("2 min 5 s");
    expect(first).toHaveTextContent("Clôturé");

    expect(within(rows[2]).getByRole("link", { name: "def456" })).toBeInTheDocument();
    expect(rows[2]).toHaveTextContent("En cours");
  });

  it("signale les valeurs indisponibles, estimées et les passages interrompus", () => {
    renderTable([
      {
        ...BASE,
        status: "INTERRUPTED",
        min_altitude_m: null,
        duration_seconds: null,
        entry_time_estimated: true,
      },
    ]);

    const row = screen.getAllByRole("row")[1];
    expect(row).toHaveTextContent("Interrompu");
    expect(row).toHaveTextContent("Estimée");
    expect(within(row).getAllByText("—")).toHaveLength(2);
  });

  it("ouvre la fiche du passage au clic sur la ligne", () => {
    renderTable([BASE]);

    fireEvent.click(screen.getByText("Domicile"));

    expect(screen.getByText("Fiche du passage")).toBeInTheDocument();
  });
});
