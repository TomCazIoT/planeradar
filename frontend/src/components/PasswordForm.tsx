import { useState, type FormEvent } from "react";

import { changePassword } from "../api/auth";
import { ApiError } from "../api/client";

type FieldName = "current_password" | "new_password" | "confirmation";

const FIELDS: { name: FieldName; label: string; autoComplete: string; help?: string }[] = [
  { name: "current_password", label: "Mot de passe actuel", autoComplete: "current-password" },
  {
    name: "new_password",
    label: "Nouveau mot de passe",
    autoComplete: "new-password",
    help: "8 caractères au moins, ni courant, ni uniquement numérique, ni proche de votre nom.",
  },
  {
    name: "confirmation",
    label: "Confirmer le nouveau mot de passe",
    autoComplete: "new-password",
  },
];

const EMPTY: Record<FieldName, string> = {
  current_password: "",
  new_password: "",
  confirmation: "",
};

/** Changement de son propre mot de passe, obligatoire ou volontaire. */
export default function PasswordForm({ onChanged }: { onChanged?: () => void }) {
  const [values, setValues] = useState(EMPTY);
  const [errors, setErrors] = useState<Partial<Record<FieldName, string>>>({});
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage(null);
    const problems: Partial<Record<FieldName, string>> = {};
    if (!values.current_password) problems.current_password = "Saisissez le mot de passe actuel.";
    if (!values.new_password) problems.new_password = "Saisissez le nouveau mot de passe.";
    else if (values.new_password !== values.confirmation) {
      problems.confirmation = "Les deux saisies diffèrent.";
    }
    setErrors(problems);
    if (Object.keys(problems).length > 0) return;

    setSaving(true);
    try {
      await changePassword(values.current_password, values.new_password);
      setValues(EMPTY);
      setMessage({ tone: "success", text: "Mot de passe modifié." });
      onChanged?.();
    } catch (error) {
      if (error instanceof ApiError && error.fieldErrors) {
        setErrors(
          Object.fromEntries(
            Object.entries(error.fieldErrors).map(([name, list]) => [name, list.join(" ")]),
          ),
        );
      }
      setMessage({
        tone: "error",
        text: error instanceof Error ? error.message : "Modification impossible.",
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="login-form" onSubmit={handleSubmit} noValidate>
      {FIELDS.map((field) => {
        const error = errors[field.name];
        const describedBy = [
          field.help && `${field.name}-help`,
          error && `${field.name}-error`,
        ].filter(Boolean);
        return (
          <div key={field.name} className="field">
            <label htmlFor={field.name}>{field.label}</label>
            <input
              id={field.name}
              type="password"
              autoComplete={field.autoComplete}
              value={values[field.name]}
              aria-invalid={Boolean(error)}
              aria-describedby={describedBy.join(" ") || undefined}
              onChange={(event) =>
                setValues((current) => ({ ...current, [field.name]: event.target.value }))
              }
            />
            {field.help && (
              <span id={`${field.name}-help`} className="field-help">
                {field.help}
              </span>
            )}
            {error && (
              <span id={`${field.name}-error`} className="field-error">
                {error}
              </span>
            )}
          </div>
        );
      })}
      {message && (
        <div
          className={`alert ${message.tone === "error" ? "alert--error" : "alert--success"}`}
          role={message.tone === "error" ? "alert" : "status"}
        >
          {message.text}
        </div>
      )}
      <button className="button button--primary login-submit" type="submit" disabled={saving}>
        {saving ? "Enregistrement..." : "Changer le mot de passe"}
      </button>
    </form>
  );
}
