import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import ConfigurationPage from "./ConfigurationPage";

const SETTINGS = {
  collection_interval_s: 60,
  collection_margin_m: 15000,
  default_site_radius_m: 1000,
  position_retention_days: 90,
  unlinked_track_retention_minutes: 60,
  max_sites: 2,
};

function settingsResponse(canEdit: boolean, overrides: Partial<typeof SETTINGS> = {}) {
  return {
    settings: { ...SETTINGS, ...overrides, updated_at: "2026-12-02T10:00:00Z", updated_by: null },
    defaults: SETTINGS,
    bounds: {
      collection_interval_s: { min: 10, max: 3600, unit: "s" },
      collection_margin_m: { min: 0, max: 50000, unit: "m" },
      default_site_radius_m: { min: 1, max: 50000, unit: "m" },
      position_retention_days: { min: 1, max: 3650, unit: "jours" },
      unlinked_track_retention_minutes: { min: 5, max: 1440, unit: "min" },
      max_sites: { min: 1, max: 500, unit: "sites" },
    },
    can_edit: canEdit,
    system: {
      timezone: "Europe/Paris",
      app_version: "0.1.0",
      opensky_configured: true,
      aircraft_db_url: "https://example.test/aircraft.csv",
      collector_tick_s: 10,
      exit_tolerance_m: 100,
      max_gap_seconds: 300,
    },
  };
}

function jsonResponse(payload: unknown, status = 200): Response {
  return { ok: status < 300, status, json: async () => payload } as Response;
}

function credentials(saved: boolean) {
  return {
    source: saved ? "interface" : "environment",
    configured: true,
    unreadable: false,
    client_id: saved ? "mon-client" : "",
    secret_set: saved,
    updated_at: saved ? "2026-12-03T10:00:00Z" : null,
    updated_by: saved ? "admin" : null,
  };
}

type Handler = (url: string, init?: RequestInit) => Response | undefined;

function stubApi(canEdit: boolean, handler: Handler = () => undefined) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const custom = handler(url, init);
    if (custom) return custom;
    if (url.startsWith("/api/system/settings/")) {
      if (init?.method === "PATCH") {
        // Comme le serveur : l'enregistrement renvoie une nouvelle date de modification.
        const saved = settingsResponse(canEdit, JSON.parse(String(init.body)));
        saved.settings.updated_at = "2026-12-02T11:00:00Z";
        return jsonResponse(saved);
      }
      return jsonResponse(settingsResponse(canEdit));
    }
    if (url === "/api/system/opensky-credentials/") {
      return jsonResponse(credentials(init?.method === "PUT"));
    }
    if (url.startsWith("/api/system/collector/")) {
      return jsonResponse({ status: "success", last_success_at: null, zones_requested: 2 });
    }
    return jsonResponse({}, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function requests(fetchMock: ReturnType<typeof stubApi>, path: string) {
  return fetchMock.mock.calls.filter(([url, init]) => url === path && init?.method !== "GET");
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ConfigurationPage", () => {
  it("affiche la configuration en lecture seule sans droits d'administration", async () => {
    stubApi(false);

    render(<ConfigurationPage />);

    expect(await screen.findByText(/Lecture seule/)).toBeInTheDocument();
    expect(screen.getByLabelText("Intervalle entre deux collectes")).toBeDisabled();
    expect(
      screen.queryByRole("button", { name: "Enregistrer les réglages" }),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("Réinitialiser les données")).not.toBeInTheDocument();
    expect(screen.getByText("Configuré")).toBeInTheDocument();
    expect(screen.queryByLabelText("Client secret")).not.toBeInTheDocument();
  });

  it("enregistre puis supprime les identifiants OpenSky", async () => {
    const fetchMock = stubApi(true);
    vi.stubGlobal(
      "confirm",
      vi.fn(() => true),
    );
    render(<ConfigurationPage />);
    const secret = await screen.findByLabelText("Client secret");
    expect(secret).toHaveAttribute("type", "password");

    fireEvent.click(screen.getByRole("button", { name: "Enregistrer les identifiants" }));
    expect(screen.getByText("Saisissez le client secret.")).toBeInTheDocument();
    expect(requests(fetchMock, "/api/system/opensky-credentials/")).toHaveLength(0);

    fireEvent.change(screen.getByLabelText("Client ID"), { target: { value: " mon-client " } });
    fireEvent.change(secret, { target: { value: "mon-secret" } });
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer les identifiants" }));

    expect(await screen.findByText(/Identifiants enregistrés/)).toBeInTheDocument();
    expect(screen.getByLabelText("Client secret")).toHaveValue("");
    expect(screen.getByLabelText("Client secret")).toHaveAttribute("placeholder", "********");
    expect(screen.getByText(/Un secret est enregistré/)).toBeInTheDocument();
    const [[, init]] = requests(fetchMock, "/api/system/opensky-credentials/");
    expect(init?.method).toBe("PUT");
    expect(JSON.parse(String(init?.body))).toEqual({
      client_id: "mon-client",
      client_secret: "mon-secret",
    });

    fireEvent.click(screen.getByRole("button", { name: "Supprimer" }));

    expect(await screen.findByText("Identifiants supprimés.")).toBeInTheDocument();
    expect(requests(fetchMock, "/api/system/opensky-credentials/")[1][1]?.method).toBe("DELETE");
  });

  it("enregistre uniquement les réglages modifiés et estime la consommation", async () => {
    const fetchMock = stubApi(true);
    render(<ConfigurationPage />);
    const interval = await screen.findByLabelText("Intervalle entre deux collectes");
    expect(
      await screen.findByText(/Environ 2\s880 requêtes OpenSky par jour pour 2 zones/),
    ).toBeInTheDocument();

    fireEvent.change(interval, { target: { value: "120" } });
    fireEvent.click(screen.getByLabelText("Conserver indéfiniment"));
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer les réglages" }));

    expect(await screen.findByText(/Réglages enregistrés/)).toBeInTheDocument();
    const [, init] = fetchMock.mock.calls.find(([, call]) => call?.method === "PATCH")!;
    expect(JSON.parse(String(init?.body))).toEqual({
      collection_interval_s: 120,
      position_retention_days: null,
    });
  });

  it("refuse une valeur hors bornes sans appeler l'API", async () => {
    const fetchMock = stubApi(true);
    render(<ConfigurationPage />);

    fireEvent.change(await screen.findByLabelText("Intervalle entre deux collectes"), {
      target: { value: "5" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer les réglages" }));

    expect(await screen.findByText(/Entre 10 et 3\s600 s\./)).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === "PATCH")).toBe(false);
  });

  it("réinitialise après confirmation et inclut l'historique avec les sites", async () => {
    const fetchMock = stubApi(true, (url) =>
      url === "/api/system/reset/"
        ? jsonResponse({ deleted: { passages: 3, sites: 1 } })
        : undefined,
    );
    render(<ConfigurationPage />);
    const zone = (await screen.findByText("Réinitialiser les données")).closest("form")!;
    const submit = within(zone).getByRole("button", { name: "Effacer définitivement" });

    fireEvent.click(within(zone).getByLabelText(/^Sites/));
    expect(within(zone).getByLabelText(/^Historique/)).toBeChecked();
    expect(submit).toBeDisabled();
    fireEvent.change(within(zone).getByLabelText(/Pour confirmer/), {
      target: { value: "SUPPRIMER" },
    });
    fireEvent.click(submit);

    expect(await within(zone).findByText(/3 passages et positions, 1 sites/)).toBeInTheDocument();
    const [[, init]] = requests(fetchMock, "/api/system/reset/");
    expect(JSON.parse(String(init?.body))).toEqual({
      categories: ["sites", "history"],
      confirmation: "SUPPRIMER",
    });
  });

  it("prévisualise puis applique un import", async () => {
    const plan = {
      settings_changes: [{ field: "collection_interval_s", current: 60, new: 120 }],
      sites_created: ["Chalet"],
      sites_updated: [],
      sites_unchanged: [],
      sites_archived: [],
    };
    const fetchMock = stubApi(true, (url, init) => {
      if (url !== "/api/system/import/") return undefined;
      const body = JSON.parse(String(init?.body));
      return jsonResponse({ applied: !body.dry_run, ...plan });
    });
    render(<ConfigurationPage />);
    const file = new File(
      [JSON.stringify({ format: "airtracker-config", version: 1, settings: SETTINGS, sites: [] })],
      "config.json",
      { type: "application/json" },
    );

    fireEvent.change(await screen.findByLabelText(/Fichier d'export/), {
      target: { files: [file] },
    });
    fireEvent.click(await screen.findByRole("button", { name: "Prévisualiser l'import" }));
    expect(await screen.findByText(/Aperçu : rien n'est encore modifié/)).toBeInTheDocument();
    expect(screen.getByText("Chalet")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Appliquer l'import" }));

    expect(await screen.findByText("Import appliqué.")).toBeInTheDocument();
    const bodies = requests(fetchMock, "/api/system/import/").map(([, init]) =>
      JSON.parse(String(init?.body)),
    );
    expect(bodies.map((body) => body.dry_run)).toEqual([true, false]);
    expect(bodies[0].mode).toBe("merge");
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.filter(([url]) => url === "/api/system/settings/").length,
      ).toBeGreaterThan(1),
    );
  });

  it("signale un fichier d'import illisible", async () => {
    stubApi(true);
    render(<ConfigurationPage />);

    fireEvent.change(await screen.findByLabelText(/Fichier d'export/), {
      target: { files: [new File(["pas du json"], "x.json")] },
    });

    expect(await screen.findByRole("alert")).toHaveTextContent("pas un JSON valide");
  });
});
