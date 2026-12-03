import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MemoryRouter, useLocation } from "react-router-dom";

import StatisticsPage from "./StatisticsPage";

function Location() {
  const { pathname, search } = useLocation();
  return <output data-testid="location">{`${pathname}${search}`}</output>;
}

function renderPage(entry = "/statistiques") {
  return render(
    <MemoryRouter initialEntries={[entry]}>
      <StatisticsPage />
      <Location />
    </MemoryRouter>,
  );
}

const CATEGORIES = [
  { key: "jet", label: "Jet" },
  { key: "unknown", label: "Inconnu" },
];

function jsonResponse(payload: unknown, status = 200): Response {
  return { ok: status < 300, status, json: async () => payload } as Response;
}

/** Une tranche par jour de la période demandée : passages le 1er décembre seulement. */
function timeline(url: string) {
  const params = new URLSearchParams(url.split("?")[1]);
  const from = params.get("date_from") ?? "";
  const to = params.get("date_to") ?? "";
  const buckets = [];
  for (let day = new Date(`${from}T00:00:00Z`); day <= new Date(`${to}T00:00:00Z`);) {
    const iso = day.toISOString().slice(0, 10);
    const active = iso === "2026-12-01";
    buckets.push({
      start: `${iso}T00:00:00+01:00`,
      total: active ? 3 : 0,
      counts: active ? { jet: 2, unknown: 1 } : {},
      collected_hours: active ? 9 : 0,
    });
    day = new Date(day.getTime() + 86_400_000);
  }
  return {
    granularity: params.get("granularity"),
    timezone: "Europe/Paris",
    categories: CATEGORIES,
    buckets,
  };
}

const PROFILE = {
  period: "week",
  unit: "per_day",
  timezone: "Europe/Paris",
  collected_hours: 30,
  categories: CATEGORIES,
  slots: Array.from({ length: 7 }, (_, index) => ({
    slot: index + 1,
    total: index === 1 ? 4 : 0,
    counts: index === 1 ? { jet: 4 } : {},
    collected_hours: index === 1 ? 12 : 0,
    average: index === 1 ? 8 : null,
    averages: index === 1 ? { jet: 8 } : {},
  })),
};

const HEATMAP = {
  unit: "per_hour",
  timezone: "Europe/Paris",
  collected_hours: 3,
  cells: [
    { weekday: 2, hour: 10, total: 3, collected_hours: 2, average: 1.5 },
    { weekday: 3, hour: 11, total: 0, collected_hours: 1, average: 0 },
    { weekday: 4, hour: 12, total: 0, collected_hours: 0, average: null },
  ],
};

function stubApi(profile: Response = jsonResponse(PROFILE)) {
  const fetchMock = vi.fn(async (url: string) => {
    if (url.startsWith("/api/sites/")) {
      return jsonResponse({
        count: 1,
        next: null,
        previous: null,
        results: [{ id: 1, name: "Domicile" }],
      });
    }
    if (url.startsWith("/api/statistics/timeline/")) return jsonResponse(timeline(url));
    if (url.startsWith("/api/statistics/profile/")) return profile;
    if (url.startsWith("/api/statistics/heatmap/")) return jsonResponse(HEATMAP);
    return jsonResponse({}, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function lastUrl(fetchMock: ReturnType<typeof stubApi>, prefix: string): string {
  const urls = fetchMock.mock.calls.map(([url]) => url).filter((url) => url.startsWith(prefix));
  return urls[urls.length - 1] ?? "";
}

beforeEach(() => {
  // Mercredi 2 décembre 2026, 11 h à Paris.
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-02T10:00:00Z"));
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("StatisticsPage", () => {
  it("affiche le mois en cours et les moyennes sur tout l'historique", async () => {
    const fetchMock = stubApi();

    renderPage();

    expect(await screen.findByText(/3 passages · 9 h de collecte/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "décembre 2026" })).toBeInTheDocument();
    expect(lastUrl(fetchMock, "/api/statistics/timeline/")).toContain(
      "date_from=2026-12-01&date_to=2026-12-31&granularity=day",
    );
    // Les jours à venir ne sont pas présentés comme « non collectés ».
    fireEvent.click(screen.getAllByRole("button", { name: "Afficher les données" })[0]);
    expect(screen.getAllByText("À venir")).toHaveLength(29);
    expect(screen.getByRole("button", { name: "Période suivante" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Ce mois-ci" })).not.toBeInTheDocument();

    expect(await screen.findByText(/Calculé sur 30 h de collecte réussie/)).toBeInTheDocument();
    const profileUrl = lastUrl(fetchMock, "/api/statistics/profile/");
    expect(profileUrl).toContain("period=week");
    expect(profileUrl).toContain("date_to=2026-12-02");
  });

  it("navigue entre les périodes et adapte le regroupement à la vue", async () => {
    const fetchMock = stubApi();
    renderPage();
    await screen.findByText(/3 passages/);

    fireEvent.click(screen.getByRole("button", { name: "Période précédente" }));
    expect(screen.getByRole("heading", { name: "novembre 2026" })).toBeInTheDocument();
    await waitFor(() =>
      expect(lastUrl(fetchMock, "/api/statistics/timeline/")).toContain(
        "date_from=2026-11-01&date_to=2026-11-30&granularity=day",
      ),
    );

    fireEvent.click(screen.getByRole("button", { name: "Ce mois-ci" }));
    fireEvent.click(screen.getByRole("button", { name: "Année" }));
    expect(screen.getByRole("heading", { name: "2026" })).toBeInTheDocument();
    await waitFor(() =>
      expect(lastUrl(fetchMock, "/api/statistics/timeline/")).toContain(
        "date_from=2026-01-01&date_to=2026-12-31&granularity=month",
      ),
    );

    fireEvent.click(screen.getByRole("button", { name: "Jour" }));
    expect(screen.getByRole("heading", { name: "mercredi 2 décembre 2026" })).toBeInTheDocument();
    await waitFor(() =>
      expect(lastUrl(fetchMock, "/api/statistics/timeline/")).toContain(
        "date_from=2026-12-02&date_to=2026-12-02&granularity=hour",
      ),
    );
  });

  it("transmet le site et la période de calcul des moyennes", async () => {
    const fetchMock = stubApi();
    renderPage();
    await screen.findByRole("option", { name: "Domicile" });

    fireEvent.change(screen.getByLabelText("Site"), { target: { value: "1" } });
    fireEvent.click(screen.getByRole("button", { name: "30 derniers jours" }));
    fireEvent.click(screen.getByRole("button", { name: "Journée type" }));

    await waitFor(() => {
      expect(lastUrl(fetchMock, "/api/statistics/timeline/")).toContain("site=1");
      const profileUrl = lastUrl(fetchMock, "/api/statistics/profile/");
      expect(profileUrl).toContain("date_from=2026-11-03&date_to=2026-12-02&site=1");
      expect(profileUrl).toContain("period=day");
    });
  });

  it("signale une erreur de chargement des moyennes", async () => {
    stubApi(jsonResponse({ detail: "Service indisponible." }, 503));

    renderPage();

    expect(await screen.findByRole("alert")).toHaveTextContent("Service indisponible.");
  });

  it("ouvre le journal sur l'heure cliquée en vue jour, sauf si elle est vide", async () => {
    stubApi(jsonResponse(PROFILE));
    // Les tranches du bouchon sont journalières : le 1er décembre porte 3 passages à 0 h.
    renderPage("/statistiques?vue=day&jour=2026-12-01&site=1");
    expect(screen.getByRole("heading", { name: "mardi 1 décembre 2026" })).toBeInTheDocument();
    await screen.findByText(/3 passages/);

    fireEvent.click(screen.getAllByRole("button", { name: "Afficher les données" })[0]);
    fireEvent.click(screen.getByRole("button", { name: "0 h – 1 h" }));

    expect(screen.getByTestId("location")).toHaveTextContent(
      "/passages?date_from=2026-12-01&date_to=2026-12-01&hour=0&site=1",
    );
  });

  it("n'ouvre rien pour une heure sans passage", async () => {
    stubApi();
    renderPage("/statistiques?vue=day&jour=2026-11-30");
    await screen.findByText("Aucune collecte réussie sur cette période.");

    expect(screen.queryByRole("button", { name: "0 h – 1 h" })).not.toBeInTheDocument();
  });

  it("affiche le calendrier de l'année et ouvre le jour cliqué", async () => {
    const fetchMock = stubApi();
    renderPage();

    const day = await screen.findByRole("button", {
      name: "mardi 1 décembre : 3 passages, 9 h de collecte",
    });
    expect(
      screen.getByRole("button", { name: "lundi 30 novembre : non collecté" }),
    ).toHaveAttribute("aria-disabled", "true");
    expect(screen.queryByRole("button", { name: /jeudi 3 décembre/ })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Année suivante" })).toBeDisabled();

    fireEvent.click(day);

    expect(screen.getByRole("heading", { name: "mardi 1 décembre 2026" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Année précédente" }));
    await waitFor(() =>
      expect(lastUrl(fetchMock, "/api/statistics/timeline/")).toContain(
        "date_from=2025-01-01&date_to=2025-12-31&granularity=day",
      ),
    );
  });

  it("parcourt le calendrier avec les flèches", async () => {
    stubApi();
    renderPage();
    const day = await screen.findByRole("button", { name: /mardi 1 décembre : 3 passages/ });

    day.focus();
    fireEvent.keyDown(day, { key: "ArrowUp" });

    expect(screen.getByRole("button", { name: /lundi 30 novembre/ })).toHaveFocus();
  });

  it("affiche la carte de chaleur et distingue zéro et non collecté", async () => {
    const fetchMock = stubApi();
    renderPage();

    fireEvent.click(screen.getByRole("button", { name: "Jour × heure" }));

    expect(
      await screen.findByRole("button", {
        name: "mardi, 10 h – 11 h : 1,5 par heure (3 passages en 2 h de collecte)",
      }),
    ).toHaveClass("heat-cell--4");
    expect(screen.getByRole("button", { name: /mercredi, 11 h – 12 h : 0 par heure/ })).toHaveClass(
      "heat-cell--0",
    );
    expect(screen.getByRole("button", { name: "jeudi, 12 h – 13 h : non collecté" })).toHaveClass(
      "heat-cell--uncollected",
    );
    expect(lastUrl(fetchMock, "/api/statistics/heatmap/")).toContain("date_to=2026-12-02");
    expect(screen.getByText(/Tendance observée, pas une prévision/)).toBeInTheDocument();
  });
});
