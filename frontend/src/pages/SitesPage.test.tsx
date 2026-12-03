import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Site } from "../api/sites";
import SitesPage from "./SitesPage";

vi.mock("../components/SitesMap", () => ({
  default: () => <div data-testid="sites-map" />,
}));

vi.mock("../components/SiteLocationPicker", () => ({
  default: () => <div data-testid="location-picker" />,
}));

const SITE: Site = {
  id: 1,
  name: "Site de test",
  address: "1 rue de Test, 33000 Bordeaux",
  latitude: 44.806,
  longitude: -0.59,
  radius_m: 1000,
  is_active: true,
  archived_at: null,
  created_at: "2026-11-25T12:00:00+00:00",
  updated_at: "2026-11-25T12:00:00+00:00",
};

function jsonResponse(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
  } as Response;
}

function page(results: Site[]) {
  return {
    count: results.length,
    next: null,
    previous: null,
    results,
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("SitesPage", () => {
  it("affiche les sites et leur rayon", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(page([SITE]))));

    render(<SitesPage />);

    expect(await screen.findByText("Site de test")).toBeInTheDocument();
    expect(screen.getByText(/1\s000\s?m/)).toBeInTheDocument();
    expect(screen.getByText("1 rue de Test, 33000 Bordeaux")).toBeInTheDocument();
    expect(screen.getByTestId("sites-map")).toBeInTheDocument();
  });

  it("bloque l'ajout quand la limite de sites est atteinte", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) =>
        String(input) === "/api/sites/options/"
          ? jsonResponse({ default_site_radius_m: 1000, max_sites: 1, can_change_limit: false })
          : jsonResponse(page([SITE])),
      ),
    );

    render(<SitesPage />);

    expect(await screen.findByText(/Limite de 1 site atteinte/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ajouter un site" })).toBeDisabled();
  });

  it("liste les sites archivés et les supprime après confirmation", async () => {
    const archived = { ...SITE, id: 7, name: "Ancien", archived_at: "2026-12-01T12:00:00+00:00" };
    let deleted = false;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/sites/options/") {
        return jsonResponse({ default_site_radius_m: 1000, max_sites: 2, can_change_limit: false });
      }
      if (url === "/api/sites/7/permanent/") {
        deleted ||= init?.method === "DELETE";
        return jsonResponse({ passages: 12, track_points: 3 });
      }
      return jsonResponse(page(deleted ? [SITE] : [SITE, archived]));
    });
    vi.stubGlobal("fetch", fetchMock);
    const confirm = vi.fn().mockReturnValueOnce(false).mockReturnValue(true);
    vi.stubGlobal("confirm", confirm);

    const user = userEvent.setup();
    render(<SitesPage />);

    expect(await screen.findByRole("heading", { name: "Sites archivés" })).toBeInTheDocument();
    const button = await screen.findByRole("button", { name: "Supprimer définitivement Ancien" });
    await user.click(button);
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining("Passages effacés : 12"));
    expect(deleted).toBe(false);

    await user.click(button);

    await waitFor(() => expect(screen.queryByText("Ancien")).not.toBeInTheDocument());
    expect(deleted).toBe(true);
  });

  it.each([
    [2, true],
    [1, false],
  ])("désarchive un site si la limite (%i) le permet", async (maxSites, allowed) => {
    const archived = { ...SITE, id: 7, name: "Ancien", archived_at: "2026-12-01T12:00:00+00:00" };
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/sites/options/") {
        return jsonResponse({
          default_site_radius_m: 1000,
          max_sites: maxSites,
          can_change_limit: false,
        });
      }
      if (url === "/api/sites/7/restore/" && init?.method === "POST") {
        return jsonResponse({ ...archived, archived_at: null });
      }
      return jsonResponse(page([SITE, archived]));
    });
    vi.stubGlobal("fetch", fetchMock);

    const user = userEvent.setup();
    render(<SitesPage />);

    const button = await screen.findByRole("button", { name: "Désarchiver Ancien" });
    await waitFor(() => expect(button).toHaveProperty("disabled", !allowed));
    await user.click(button);

    const restored = () => fetchMock.mock.calls.some(([url]) => url === "/api/sites/7/restore/");
    if (allowed) await waitFor(() => expect(restored()).toBe(true));
    else expect(restored()).toBe(false);
  });

  it("affiche un état vide sans site", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse(page([]))));

    render(<SitesPage />);

    expect(await screen.findByText("Aucun site configuré pour le moment.")).toBeInTheDocument();
  });

  it("crée un site à partir d'une adresse géocodée", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url === "/api/geocoding/search/") {
        return jsonResponse({
          results: [
            {
              label: "1 rue de Test, 33000 Bordeaux",
              latitude: 44.806,
              longitude: -0.59,
            },
          ],
        });
      }
      if (url === "/api/sites/" && method === "POST") {
        return jsonResponse({ ...SITE, id: 2, name: "Domicile" }, 201);
      }
      if (url === "/api/sites/options/") {
        return jsonResponse({ default_site_radius_m: 1000, max_sites: 2, can_change_limit: false });
      }
      if (url.startsWith("/api/sites/")) {
        return jsonResponse(page([]));
      }
      throw new Error(`Requête inattendue : ${method} ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);

    const user = userEvent.setup();
    render(<SitesPage />);

    await screen.findByText("Aucun site configuré pour le moment.");
    await user.click(screen.getByRole("button", { name: "Ajouter un site" }));
    await user.type(screen.getByLabelText("Nom du site"), "Domicile");
    await user.type(screen.getByLabelText("Adresse"), "1 rue de Test");
    await user.click(screen.getByRole("button", { name: "Rechercher" }));

    const resultButton = await screen.findByRole("button", {
      name: "1 rue de Test, 33000 Bordeaux",
    });
    await user.click(resultButton);
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          ([url, init]) => url === "/api/sites/" && init?.method === "POST",
        ),
      ).toBe(true);
    });

    const createCall = fetchMock.mock.calls.find(
      ([url, init]) => url === "/api/sites/" && init?.method === "POST",
    );
    expect(JSON.parse(String(createCall?.[1]?.body))).toMatchObject({
      name: "Domicile",
      latitude: 44.806,
      longitude: -0.59,
      radius_m: 1000,
      is_active: true,
    });
  });

  it("archive un site après confirmation", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      if (method === "DELETE") {
        return jsonResponse(null, 204);
      }
      return jsonResponse(page([SITE]));
    });
    vi.stubGlobal("fetch", fetchMock);
    vi.spyOn(window, "confirm").mockReturnValue(true);

    const user = userEvent.setup();
    render(<SitesPage />);

    await screen.findByText("Site de test");
    await user.click(screen.getByRole("button", { name: "Archiver" }));

    await waitFor(() => {
      expect(
        fetchMock.mock.calls.some(
          ([url, init]) => url === "/api/sites/1/" && init?.method === "DELETE",
        ),
      ).toBe(true);
    });
  });
});
