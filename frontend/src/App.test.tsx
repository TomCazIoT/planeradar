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
    expect(screen.queryByRole("link", { name: "Configuration" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Utilisateurs" })).not.toBeInTheDocument();
  });

  it("ouvre la configuration et les utilisateurs à l'administrateur", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        mockJsonResponse({
          authenticated: true,
          username: "chef",
          is_superuser: true,
          csrf_token: "csrf",
        }),
      ),
    );

    render(<App />);

    expect(await screen.findByRole("link", { name: "Configuration" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Utilisateurs" })).toBeInTheDocument();
  });

  it("impose de changer un mot de passe provisoire avant tout", async () => {
    const fetchMock = vi.fn(async (url: string) => {
      if (url === "/api/auth/password/") return { ok: true, status: 204 } as Response;
      return mockJsonResponse({
        authenticated: true,
        username: "pilote",
        must_change_password: true,
        csrf_token: "csrf",
      });
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<App />);

    expect(
      await screen.findByRole("heading", { name: "Choisissez votre mot de passe" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Tableau de bord" })).not.toBeInTheDocument();

    await user.type(screen.getByLabelText("Mot de passe actuel"), "provisoire");
    await user.type(screen.getByLabelText("Nouveau mot de passe"), "Nuage-Altitude-4821");
    await user.type(screen.getByLabelText("Confirmer le nouveau mot de passe"), "autre");
    await user.click(screen.getByRole("button", { name: "Changer le mot de passe" }));
    expect(screen.getByText("Les deux saisies diffèrent.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalledWith("/api/auth/password/", expect.anything());

    await user.clear(screen.getByLabelText("Confirmer le nouveau mot de passe"));
    await user.type(
      screen.getByLabelText("Confirmer le nouveau mot de passe"),
      "Nuage-Altitude-4821",
    );
    await user.click(screen.getByRole("button", { name: "Changer le mot de passe" }));

    expect(await screen.findByRole("link", { name: "Tableau de bord" })).toBeInTheDocument();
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
