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
