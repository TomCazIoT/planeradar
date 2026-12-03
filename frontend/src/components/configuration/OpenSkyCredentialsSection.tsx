import { useState, type FormEvent } from "react";

import { ApiError } from "../../api/client";
import {
  deleteOpenSkyCredentials,
  fetchOpenSkyCredentials,
  saveOpenSkyCredentials,
  type OpenSkyCredentials,
} from "../../api/system";
import { useAbortableRequest } from "../../hooks/useAbortableRequest";

// Repère visuel d'un secret existant : longueur fixe, sans rapport avec le vrai secret.
const SECRET_MASK = "********";

function secretHelp(credentials: OpenSkyCredentials): string {
  if (credentials.unreadable) return "Stocké chiffré, jamais réaffiché.";
  if (credentials.secret_set) {
    return "Un secret est enregistré ; il n'est jamais réaffiché. Saisissez-le de nouveau pour le remplacer.";
  }
  if (credentials.source === "environment") {
    return "Un secret est défini dans le fichier .env. Une saisie ici le remplace.";
  }
  return "Stocké chiffré, jamais réaffiché.";
}

const SOURCE_LABELS: Record<OpenSkyCredentials["source"], string> = {
  interface: "Identifiants saisis ici.",
  environment: "Identifiants lus dans le fichier .env.",
  none: "Aucun identifiant : aucune collecte n'est possible.",
};

interface CredentialsFormProps {
  initial: OpenSkyCredentials;
  onChanged: () => void;
}

function CredentialsForm({ initial, onChanged }: CredentialsFormProps) {
  const [current, setCurrent] = useState(initial);
  const [clientId, setClientId] = useState(initial.client_id);
  const [clientSecret, setClientSecret] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<OpenSkyCredentials>, success: string) {
    setMessage(null);
    setErrors({});
    setBusy(true);
    try {
      const next = await action();
      setCurrent(next);
      setClientId(next.client_id);
      setClientSecret("");
      setMessage({ tone: "success", text: success });
      onChanged();
    } catch (error) {
      if (error instanceof ApiError && error.fieldErrors) {
        setErrors(
          Object.fromEntries(
            Object.entries(error.fieldErrors).map(([name, list]) => [name, list[0]]),
          ),
        );
      }
      setMessage({
        tone: "error",
        text: error instanceof Error ? error.message : "Opération impossible.",
      });
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problems: Record<string, string> = {};
    if (!clientId.trim()) problems.client_id = "Saisissez le client ID.";
    if (!clientSecret.trim()) problems.client_secret = "Saisissez le client secret.";
    if (Object.keys(problems).length > 0) {
      setMessage(null);
      setErrors(problems);
      return;
    }
    void run(
      () => saveOpenSkyCredentials(clientId.trim(), clientSecret.trim()),
      "Identifiants enregistrés. Ils s'appliquent à la prochaine collecte.",
    );
  }

  function handleDelete() {
    if (!window.confirm("Supprimer les identifiants OpenSky saisis ici ?")) return;
    void run(deleteOpenSkyCredentials, "Identifiants supprimés.");
  }

  const fields = [
    {
      name: "client_id",
      label: "Client ID",
      type: "text",
      autoComplete: "off",
      placeholder: undefined,
      value: clientId,
      onChange: setClientId,
      help: "Identifiant du client API créé sur votre compte OpenSky.",
    },
    {
      name: "client_secret",
      label: "Client secret",
      type: "password",
      autoComplete: "new-password",
      placeholder: current.configured ? SECRET_MASK : undefined,
      value: clientSecret,
      onChange: setClientSecret,
      help: secretHelp(current),
    },
  ];

  return (
    <form onSubmit={handleSubmit} noValidate>
      <p className="muted">
        {SOURCE_LABELS[current.source]}
        {current.updated_by &&
          current.updated_at &&
          ` Modifiés par ${current.updated_by} le ${new Date(current.updated_at).toLocaleString("fr-FR")}.`}
      </p>
      {current.unreadable && (
        <div className="alert alert--error" role="alert">
          Le secret enregistré est illisible (clé de l'application modifiée). Saisissez-le de
          nouveau.
        </div>
      )}
      <fieldset className="settings-group" disabled={busy}>
        <legend>Client API</legend>
        {fields.map((field) => {
          const id = `opensky_${field.name}`;
          const error = errors[field.name];
          return (
            <div key={field.name} className="field settings-field">
              <label htmlFor={id}>{field.label}</label>
              <input
                id={id}
                type={field.type}
                autoComplete={field.autoComplete}
                spellCheck={false}
                maxLength={255}
                placeholder={field.placeholder}
                value={field.value}
                aria-invalid={Boolean(error)}
                aria-describedby={`${id}-help${error ? ` ${id}-error` : ""}`}
                onChange={(event) => field.onChange(event.target.value)}
              />
              <span id={`${id}-help`} className="field-help">
                {field.help}
              </span>
              {error && (
                <span id={`${id}-error`} className="field-error">
                  {error}
                </span>
              )}
            </div>
          );
        })}
      </fieldset>

      {message && (
        <div
          className={`alert ${message.tone === "error" ? "alert--error" : "alert--success"}`}
          role={message.tone === "error" ? "alert" : "status"}
        >
          {message.text}
        </div>
      )}
      <div className="form-actions">
        <button type="submit" className="button button--primary" disabled={busy}>
          Enregistrer les identifiants
        </button>
        {current.secret_set && (
          <button type="button" className="button" disabled={busy} onClick={handleDelete}>
            Supprimer
          </button>
        )}
      </div>
    </form>
  );
}

/** Saisie des identifiants OpenSky, réservée aux administrateurs. */
export default function OpenSkyCredentialsSection({ onChanged }: { onChanged: () => void }) {
  const request = useAbortableRequest(
    (signal) => fetchOpenSkyCredentials(signal),
    "opensky-credentials",
  );
  return (
    <section className="card settings-form" aria-labelledby="opensky-title">
      <div className="card-header">
        <h2 id="opensky-title">Accès OpenSky</h2>
      </div>
      {request.status === "loading" && <p className="muted">Chargement des identifiants...</p>}
      {request.status === "error" && (
        <div className="alert alert--error" role="alert">
          {request.message}
        </div>
      )}
      {request.status === "ready" && (
        <CredentialsForm initial={request.data} onChanged={onChanged} />
      )}
    </section>
  );
}
