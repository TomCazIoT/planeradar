import { useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import {
  createUser,
  deleteUser,
  fetchUsers,
  resetUserPassword,
  setUserActive,
  type IssuedPassword,
  type UserAccount,
} from "../api/users";
import Pagination from "../components/Pagination";
import StatusBadge from "../components/StatusBadge";
import { displayedData, useAbortableRequest } from "../hooks/useAbortableRequest";
import { formatDateTime } from "../utils/format";

const PAGE_SIZE = 25;

function TemporaryPassword({ issued, onClose }: { issued: IssuedPassword; onClose: () => void }) {
  const [copied, setCopied] = useState<string | null>(null);

  async function copy() {
    try {
      // Indisponible hors HTTPS ou localhost : le texte reste sélectionnable.
      await navigator.clipboard.writeText(issued.temporary_password);
      setCopied("Copié.");
    } catch {
      setCopied("Copie impossible : sélectionnez le texte.");
    }
  }

  return (
    <section className="card" aria-labelledby="temporary-title">
      <div className="card-header">
        <h2 id="temporary-title">Mot de passe provisoire de {issued.user.username}</h2>
      </div>
      <p>
        <code className="temporary-password">{issued.temporary_password}</code>
      </p>
      <p className="field-help">
        Affiché une seule fois : transmettez-le maintenant. Il devra être changé à la prochaine
        connexion.
      </p>
      <div className="site-actions">
        <button type="button" className="button button--secondary" onClick={() => void copy()}>
          Copier
        </button>
        <button type="button" className="button button--secondary" onClick={onClose}>
          J'ai noté le mot de passe
        </button>
        {copied && (
          <span className="muted" role="status">
            {copied}
          </span>
        )}
      </div>
    </section>
  );
}

function CreateUserForm({ onCreated }: { onCreated: (issued: IssuedPassword) => void }) {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!username.trim()) {
      setError("Saisissez un nom d'utilisateur.");
      return;
    }
    setError(null);
    setSaving(true);
    try {
      const issued = await createUser(username.trim(), email.trim());
      setUsername("");
      setEmail("");
      onCreated(issued);
    } catch (requestError) {
      setError(requestError instanceof ApiError ? requestError.message : "La création a échoué.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="card" onSubmit={handleSubmit} aria-labelledby="create-user-title" noValidate>
      <div className="card-header">
        <h2 id="create-user-title">Nouvel utilisateur</h2>
      </div>
      <div className="form-grid">
        <div className="field">
          <label htmlFor="new-username">Nom d'utilisateur</label>
          <input
            id="new-username"
            type="text"
            autoComplete="off"
            maxLength={150}
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="new-email">Adresse e-mail (facultative)</label>
          <input
            id="new-email"
            type="email"
            autoComplete="off"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </div>
      </div>
      {error && (
        <div className="alert alert--error" role="alert">
          {error}
        </div>
      )}
      <div className="form-actions">
        <button type="submit" className="button button--primary" disabled={saving}>
          Créer le compte
        </button>
      </div>
    </form>
  );
}

export default function UsersPage() {
  const [page, setPage] = useState(1);
  const [reloadToken, setReloadToken] = useState(0);
  const [issued, setIssued] = useState<IssuedPassword | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const request = useAbortableRequest(
    (signal) => fetchUsers(page, PAGE_SIZE, signal),
    `users-${page}-${reloadToken}`,
  );
  const data = displayedData(request);
  const reload = () => setReloadToken((token) => token + 1);

  async function run(user: UserAccount, question: string | null, action: () => Promise<void>) {
    if (question && !window.confirm(question)) return;
    setBusyId(user.id);
    setActionError(null);
    try {
      await action();
      reload();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "L'opération a échoué.");
    } finally {
      setBusyId(null);
    }
  }

  const reset = (user: UserAccount) =>
    run(
      user,
      `Réinitialiser le mot de passe de « ${user.username} » ? Ses sessions seront fermées.`,
      async () => setIssued(await resetUserPassword(user.id)),
    );

  const toggle = (user: UserAccount) =>
    run(user, null, async () => {
      await setUserActive(user.id, !user.is_active);
    });

  const remove = (user: UserAccount) =>
    run(
      user,
      `Supprimer définitivement le compte « ${user.username} » ? Cette action est irréversible.`,
      async () => {
        await deleteUser(user.id);
        if (issued?.user.id === user.id) setIssued(null);
        // Dernier compte d'une page : revenir à la précédente.
        if (page > 1 && data?.results.length === 1) setPage(page - 1);
      },
    );

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Utilisateurs</h1>
          <p className="page-subtitle">
            Les utilisateurs ont accès à tout, sauf à la configuration et à cette page.
          </p>
        </div>
      </header>

      {issued && (
        <TemporaryPassword
          key={issued.temporary_password}
          issued={issued}
          onClose={() => setIssued(null)}
        />
      )}

      <CreateUserForm
        onCreated={(next) => {
          setIssued(next);
          reload();
        }}
      />

      {actionError && (
        <div className="alert alert--error" role="alert">
          <p>{actionError}</p>
        </div>
      )}

      <section className="card" aria-labelledby="users-title">
        <div className="card-header">
          <h2 id="users-title">Comptes</h2>
          {data && (
            <span className="muted">
              {data.count} compte{data.count > 1 ? "s" : ""}
            </span>
          )}
        </div>
        {request.status === "error" && (
          <div className="alert alert--error" role="alert">
            <p>{request.message}</p>
          </div>
        )}
        {request.status === "loading" && !data && <p className="muted">Chargement...</p>}
        {data && (
          <ul className="site-list">
            {data.results.map((user) => (
              <li key={user.id} className="site-card">
                <div className="site-card-header">
                  <h3>{user.username}</h3>
                  <StatusBadge tone={user.is_active ? "positive" : "neutral"}>
                    {user.is_active ? "Actif" : "Désactivé"}
                  </StatusBadge>
                </div>
                <p className="site-address">
                  {user.email || "Sans adresse e-mail"}
                  {user.must_change_password && " · Mot de passe provisoire"}
                </p>
                <dl className="site-meta">
                  <div>
                    <dt>Type</dt>
                    <dd>{user.is_superuser ? "Administrateur" : "Utilisateur"}</dd>
                  </div>
                  <div>
                    <dt>Dernière connexion</dt>
                    <dd>{user.last_login ? formatDateTime(user.last_login) : "Jamais"}</dd>
                  </div>
                </dl>
                <div className="site-actions">
                  {!user.is_superuser && (
                    <>
                      <button
                        type="button"
                        className="button button--secondary"
                        aria-label={`Réinitialiser le mot de passe de ${user.username}`}
                        disabled={busyId === user.id}
                        onClick={() => void reset(user)}
                      >
                        Réinitialiser
                      </button>
                      <button
                        type="button"
                        className="button button--secondary"
                        aria-label={`${user.is_active ? "Désactiver" : "Réactiver"} ${user.username}`}
                        disabled={busyId === user.id}
                        onClick={() => void toggle(user)}
                      >
                        {user.is_active ? "Désactiver" : "Réactiver"}
                      </button>
                      <button
                        type="button"
                        className="button button--danger"
                        aria-label={`Supprimer ${user.username}`}
                        disabled={busyId === user.id}
                        onClick={() => void remove(user)}
                      >
                        Supprimer
                      </button>
                    </>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
        {data && data.count > PAGE_SIZE && (
          <Pagination
            page={page}
            pageCount={Math.ceil(data.count / PAGE_SIZE)}
            onPageChange={setPage}
            label="Pagination des utilisateurs"
            disabled={request.status === "loading"}
          />
        )}
      </section>
    </>
  );
}
