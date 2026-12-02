import { useState, type FormEvent } from "react";

import { login, type SessionInfo } from "../api/auth";

interface LoginPageProps {
  onAuthenticated: (session: Omit<SessionInfo, "csrf_token">) => void;
}

export default function LoginPage({ onAuthenticated }: LoginPageProps) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      onAuthenticated(await login({ username, password, rememberMe }));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Connexion impossible.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-panel" aria-labelledby="login-title">
        <div className="brand-mark login-mark" aria-hidden="true">
          <span />
        </div>
        <h1 id="login-title">AirTracker</h1>
        <p className="page-subtitle">Connectez-vous pour retrouver votre surveillance.</p>
        <form className="login-form" onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="username">Nom d'utilisateur</label>
            <input
              id="username"
              name="username"
              type="text"
              autoComplete="username"
              required
              value={username}
              onChange={(event) => setUsername(event.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="password">Mot de passe</label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
          <div className="checkbox-row">
            <input
              id="remember-me"
              name="remember_me"
              type="checkbox"
              checked={rememberMe}
              aria-describedby="remember-me-help"
              onChange={(event) => setRememberMe(event.target.checked)}
            />
            <label htmlFor="remember-me">
              Rester connecté
              <span id="remember-me-help" className="field-help">
                Sur cet appareil uniquement. À éviter sur un ordinateur partagé.
              </span>
            </label>
          </div>
          {error && (
            <div className="alert alert--error" role="alert">
              {error}
            </div>
          )}
          <button
            className="button button--primary login-submit"
            type="submit"
            disabled={submitting}
          >
            {submitting ? "Connexion..." : "Se connecter"}
          </button>
        </form>
      </section>
    </main>
  );
}
