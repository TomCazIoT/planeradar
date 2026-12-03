import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { UserAccount } from "../api/users";
import UsersPage from "./UsersPage";

const ADMIN: UserAccount = {
  id: 1,
  username: "chef",
  email: "",
  is_superuser: true,
  is_active: true,
  must_change_password: false,
  last_login: null,
  date_joined: "2026-12-01T10:00:00Z",
};
const PILOT: UserAccount = { ...ADMIN, id: 2, username: "pilote", is_superuser: false };

function jsonResponse(payload: unknown, status = 200): Response {
  return { ok: status < 300, status, json: async () => payload } as Response;
}

function stubApi() {
  const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    if (method === "GET") return jsonResponse({ count: 2, results: [ADMIN, PILOT] });
    if (method === "DELETE") return { ok: true, status: 204 } as Response;
    if (method === "PATCH") return jsonResponse({ ...PILOT, is_active: false });
    return jsonResponse({ user: PILOT, temporary_password: "Provisoire234abc" }, 201);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function writes(fetchMock: ReturnType<typeof stubApi>) {
  return fetchMock.mock.calls
    .filter(([, init]) => init?.method && init.method !== "GET")
    .map(([url, init]) => `${init?.method} ${url}`);
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("UsersPage", () => {
  it("ne propose aucune action sur un administrateur", async () => {
    stubApi();
    render(<UsersPage />);

    expect(await screen.findByRole("button", { name: "Supprimer pilote" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Supprimer chef" })).not.toBeInTheDocument();
  });

  it("crée un compte et affiche le mot de passe provisoire une fois", async () => {
    const fetchMock = stubApi();
    const user = userEvent.setup();
    render(<UsersPage />);

    await user.type(screen.getByLabelText("Nom d'utilisateur"), "pilote");
    await user.click(screen.getByRole("button", { name: "Créer le compte" }));

    expect(await screen.findByText("Provisoire234abc")).toBeInTheDocument();
    expect(writes(fetchMock)).toEqual(["POST /api/users/"]);
    await user.click(screen.getByRole("button", { name: "J'ai noté le mot de passe" }));
    expect(screen.queryByText("Provisoire234abc")).not.toBeInTheDocument();
  });

  it("désactive, puis supprime seulement après confirmation", async () => {
    const fetchMock = stubApi();
    const confirm = vi.fn().mockReturnValueOnce(false).mockReturnValue(true);
    vi.stubGlobal("confirm", confirm);
    const user = userEvent.setup();
    render(<UsersPage />);

    await user.click(await screen.findByRole("button", { name: "Désactiver pilote" }));
    const remove = screen.getByRole("button", { name: "Supprimer pilote" });
    await waitFor(() => expect(remove).toBeEnabled());
    await user.click(remove);
    expect(writes(fetchMock)).toEqual(["PATCH /api/users/2/"]);

    await user.click(remove);

    await waitFor(() => expect(writes(fetchMock)).toContain("DELETE /api/users/2/"));
  });
});
