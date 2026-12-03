import PasswordForm from "../components/PasswordForm";

interface ForcedPasswordPageProps {
  username: string;
  onChanged: () => void;
  onLogout: () => void;
  logoutError: string | null;
}

/** Première connexion : le mot de passe provisoire doit être remplacé. */
export default function ForcedPasswordPage({
  username,
  onChanged,
  onLogout,
  logoutError,
}: ForcedPasswordPageProps) {
  return (
    <main className="login-page">
      <section className="login-panel" aria-labelledby="forced-title">
        <h1 id="forced-title">Choisissez votre mot de passe</h1>
        <p className="page-subtitle">
          {username}, remplacez le mot de passe provisoire pour accéder à l'application.
        </p>
        <PasswordForm onChanged={onChanged} />
        {logoutError && (
          <p className="field-error" role="alert">
            {logoutError}
          </p>
        )}
        <button className="button button--secondary" type="button" onClick={onLogout}>
          Se déconnecter
        </button>
      </section>
    </main>
  );
}
