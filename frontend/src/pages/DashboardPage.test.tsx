import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import DashboardPage from "./DashboardPage";

vi.mock("../components/SitesMap", () => ({
  default: () => <div data-testid="sites-map" />,
}));

const PASSAGE = {
  id: 7,
  site_name: "Maison",
  icao24: "abc123",
  callsign: "AFR123",
  started_at: "2026-11-27T10:00:00+00:00",
  status: "OPEN",
};

function jsonResponse(payload: unknown, status = 200): Response {
  return { ok: status < 300, status, json: async () => payload } as Response;
}

function page(results: unknown[], count = results.length) {
  return jsonResponse({ count, next: null, previous: null, results });
}

function stubApi(collector: Response, latestCount = 1) {
  const fetchMock = vi.fn(async (url: string) => {
    if (url.startsWith("/api/system/collector/")) return collector;
    if (url.startsWith("/api/system/status/")) return jsonResponse({ status: "ok" });
    if (url.startsWith("/api/passages/")) {
      if (url.includes("date_from")) return page([PASSAGE], 12);
      if (url.includes("status=OPEN")) return page([PASSAGE]);
      const pageNumber = Number(new URLSearchParams(url.split("?")[1]).get("page"));
      return page(
        [{ ...PASSAGE, id: 100 + pageNumber, callsign: `LAT${pageNumber}` }],
        latestCount,
      );
    }
    return page([]);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderPage() {
  render(
    <MemoryRouter>
      <DashboardPage />
    </MemoryRouter>,
  );
}

function indicator(label: string) {
  return screen.getByText(label, { selector: "dt" }).nextElementSibling;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("DashboardPage", () => {
  it("affiche les indicateurs et les passages en cours", async () => {
    stubApi(jsonResponse({ status: "success", last_success_at: "2026-11-27T10:05:00+00:00" }));

    renderPage();

    expect(await screen.findByRole("link", { name: "AFR123" })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "LAT1" })).toBeInTheDocument();
    expect(indicator("Passages aujourd'hui")).toHaveTextContent("12");
    expect(indicator("Passages en cours")).toHaveTextContent("1");
    expect(indicator("Dernière collecte réussie")).toHaveTextContent("2026");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("pagine les derniers passages par 10 côté serveur", async () => {
    const fetchMock = stubApi(
      jsonResponse({ status: "success", last_success_at: "2026-11-27T10:05:00+00:00" }),
      25,
    );

    renderPage();

    expect(await screen.findByRole("link", { name: "LAT1" })).toBeInTheDocument();
    expect(screen.getByText("25 passages")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("/api/passages/?page=1&page_size=10", expect.anything());
    const pagination = screen.getByRole("navigation", {
      name: "Pagination des derniers passages",
    });
    expect(pagination).toHaveTextContent("Page 1 sur 3");
    expect(screen.getByRole("button", { name: "Précédent" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Suivant" }));

    expect(await screen.findByRole("link", { name: "LAT2" })).toBeInTheDocument();
    expect(pagination).toHaveTextContent("Page 2 sur 3");
    expect(screen.queryByRole("link", { name: "LAT1" })).not.toBeInTheDocument();
  });

  it("signale une collecte en échec", async () => {
    stubApi(jsonResponse({ status: "failed", last_success_at: null }));

    renderPage();

    expect(await screen.findByRole("alert")).toHaveTextContent("La dernière collecte a échoué.");
    expect(indicator("Dernière collecte réussie")).toHaveTextContent("Aucune");
  });

  it("n'affiche pas de valeur inventée quand une donnée est indisponible", async () => {
    stubApi(jsonResponse({}, 500));

    renderPage();

    expect(await screen.findByRole("alert")).toHaveTextContent("indisponibles");
    expect(indicator("Dernière collecte réussie")).toHaveTextContent("Indisponible");
  });
});
