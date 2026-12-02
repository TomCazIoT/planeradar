import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { login } from "../api/auth";
import LoginPage from "./LoginPage";

vi.mock("../api/auth", () => ({ login: vi.fn() }));

describe("LoginPage", () => {
  it("soumet les identifiants puis transmet la session authentifiée", async () => {
    const onAuthenticated = vi.fn();
    vi.mocked(login).mockResolvedValue({ authenticated: true, username: "pilot" });
    render(<LoginPage onAuthenticated={onAuthenticated} />);

    fireEvent.change(screen.getByLabelText("Nom d'utilisateur"), {
      target: { value: "pilot" },
    });
    fireEvent.change(screen.getByLabelText("Mot de passe"), {
      target: { value: "secret" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Se connecter" }));

    await waitFor(() => {
      expect(login).toHaveBeenCalledWith({
        username: "pilot",
        password: "secret",
        rememberMe: false,
      });
      expect(onAuthenticated).toHaveBeenCalledWith({ authenticated: true, username: "pilot" });
    });
  });

  it("transmet l'option rester connecté lorsqu'elle est cochée", async () => {
    vi.mocked(login).mockResolvedValue({ authenticated: true, username: "pilot" });
    render(<LoginPage onAuthenticated={vi.fn()} />);

    const rememberMe = screen.getByRole("checkbox", { name: /Rester connecté/ });
    expect(rememberMe).not.toBeChecked();

    fireEvent.change(screen.getByLabelText("Nom d'utilisateur"), {
      target: { value: "pilot" },
    });
    fireEvent.change(screen.getByLabelText("Mot de passe"), {
      target: { value: "secret" },
    });
    fireEvent.click(rememberMe);
    fireEvent.click(screen.getByRole("button", { name: "Se connecter" }));

    await waitFor(() => {
      expect(login).toHaveBeenCalledWith({
        username: "pilot",
        password: "secret",
        rememberMe: true,
      });
    });
  });

  it("affiche une erreur lorsque les identifiants sont refusés", async () => {
    vi.mocked(login).mockRejectedValue(new Error("Nom d'utilisateur ou mot de passe incorrect."));
    render(<LoginPage onAuthenticated={vi.fn()} />);

    fireEvent.change(screen.getByLabelText("Nom d'utilisateur"), {
      target: { value: "pilot" },
    });
    fireEvent.change(screen.getByLabelText("Mot de passe"), {
      target: { value: "wrong" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Se connecter" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Nom d'utilisateur ou mot de passe incorrect.",
    );
  });
});
