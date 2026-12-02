import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import ServiceStatusPage from "./pages/ServiceStatusPage";

const SYSTEM_STATUS = {
  status: "ok",
  version: "0.1.0",
  server_time: "2026-11-25T12:00:00+00:00",
  timezone: "Europe/Paris",
  checks: { database: "ok", cache: "ok" },
};

function mockJsonResponse(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
  } as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("affiche la navigation", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          mockJsonResponse({ authenticated: true, username: "pilot", csrf_token: "csrf" }),
        ),
    );

    render(<App />);

    expect(await screen.findByRole("link", { name: "Tableau de bord" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "État du service" })).toBeInTheDocument();
  });
});

describe("ServiceStatusPage", () => {
  it("affiche l'état des services", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(mockJsonResponse(SYSTEM_STATUS)));

    render(<ServiceStatusPage />);

    expect(await screen.findAllByText("Disponible")).toHaveLength(2);
    expect(screen.getByText("Opérationnel")).toBeInTheDocument();
  });

  it("affiche un message clair lorsque l'API est indisponible", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Network error")));

    render(<ServiceStatusPage />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Le service ne répond pas. Vérifiez que l'application est démarrée.",
    );
  });

  it("permet de relancer la vérification après une erreur", async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new TypeError("Network error"))
      .mockResolvedValue(mockJsonResponse(SYSTEM_STATUS));
    vi.stubGlobal("fetch", fetchMock);

    render(<ServiceStatusPage />);

    const retryButton = await screen.findByRole("button", { name: "Réessayer" });
    await userEvent.click(retryButton);

    expect(await screen.findByText("Opérationnel")).toBeInTheDocument();
  });
});

describe("ServiceStatusPage — connexion OpenSky", () => {
  const recent = "2026-11-25T11:59:00+00:00";

  it.each([
    ["Connectée", true, { status: "success", ended_at: recent, zones_requested: 1 }],
    ["Partielle", true, { status: "partial", ended_at: recent, zones_requested: 2 }],
    ["Indisponible", true, { status: "failed", ended_at: recent, zones_requested: 1 }],
    ["Non configurée", false, { status: "failed", ended_at: recent, zones_requested: 1 }],
    ["Non vérifiée", true, { status: "never_run" }],
    ["Non vérifiée", true, { status: "success", ended_at: recent, zones_requested: 0 }],
    [
      "Non vérifiée",
      true,
      { status: "success", ended_at: "2026-11-25T11:00:00+00:00", zones_requested: 1 },
    ],
  ])("affiche « %s »", async (label, configured, collector) => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url === "/api/system/opensky/") return mockJsonResponse({ configured });
        if (url === "/api/system/collector/") return mockJsonResponse(collector);
        return mockJsonResponse(SYSTEM_STATUS);
      }),
    );

    render(<ServiceStatusPage />);

    expect(await screen.findByText(label)).toBeInTheDocument();
  });
});
