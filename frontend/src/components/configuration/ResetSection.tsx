import { useState, type FormEvent } from "react";

import { resetData, type ResetCategory } from "../../api/system";

const CONFIRMATION_WORD = "SUPPRIMER";

const CATEGORIES: { value: ResetCategory; label: string; help: string }[] = [
  {
    value: "history",
    label: "Historique",
    help: "Passages, positions, trajectoires et derniers états des aéronefs.",
  },
  {
    value: "collections",
    label: "Journal des collectes",
    help: "Les moyennes des statistiques repartiront de zéro (heures collectées).",
  },
  {
    value: "sites",
    label: "Sites",
    help: "Supprime aussi tout l'historique, lié aux sites.",
  },
  {
    value: "settings",
    label: "Réglages",
    help: "Retour aux valeurs initiales de l'environnement.",
  },
];

const DELETED_LABELS: Record<string, string> = {
  track_points: "points de trajectoire",
  passages: "passages et positions",
  aircraft_states: "états d'aéronefs",
  collection_runs: "collectes",
  sites: "sites",
  settings: "réglages réinitialisés",
};

/** Réinitialisation des données par catégorie, avec confirmation saisie. */
export default function ResetSection({ onReset }: { onReset: () => void }) {
  const [selected, setSelected] = useState<Set<ResetCategory>>(() => new Set());
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deleted, setDeleted] = useState<Record<string, number> | null>(null);

  // Supprimer les sites efface leur historique : la case est cochée d'office.
  const effective = new Set(selected);
  if (effective.has("sites")) effective.add("history");
  const ready = effective.size > 0 && confirmation === CONFIRMATION_WORD;

  function toggle(category: ResetCategory, checked: boolean) {
    setDeleted(null);
    setSelected((current) => {
      const next = new Set(current);
      if (checked) next.add(category);
      else next.delete(category);
      return next;
    });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!ready) return;
    setBusy(true);
    setError(null);
    try {
      const result = await resetData([...effective], confirmation);
      setDeleted(result.deleted);
      setSelected(new Set());
      setConfirmation("");
      onReset();
    } catch (resetFailure) {
      setError(
        resetFailure instanceof Error ? resetFailure.message : "Réinitialisation impossible.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card danger-zone" onSubmit={handleSubmit} aria-labelledby="reset-title">
      <div className="card-header">
        <h2 id="reset-title">Réinitialiser les données</h2>
      </div>
      <p className="muted">
        Action définitive : exportez la configuration ou faites une sauvegarde PostgreSQL avant. La
        base des aéronefs OpenSky et les comptes utilisateurs ne sont jamais effacés.
      </p>
      <fieldset className="settings-group" disabled={busy}>
        <legend>Données à effacer</legend>
        {CATEGORIES.map((category) => {
          const forced = category.value === "history" && selected.has("sites");
          return (
            <label key={category.value} className="checkbox-row">
              <input
                type="checkbox"
                checked={effective.has(category.value)}
                disabled={forced}
                onChange={(event) => toggle(category.value, event.target.checked)}
              />
              <span>
                {category.label}
                <span className="field-help">
                  {category.help}
                  {forced && " Inclus car les sites sont supprimés."}
                </span>
              </span>
            </label>
          );
        })}
      </fieldset>
      <div className="field">
        <label htmlFor="reset-confirmation">
          Pour confirmer, saisissez « {CONFIRMATION_WORD} »
        </label>
        <input
          id="reset-confirmation"
          type="text"
          autoComplete="off"
          value={confirmation}
          disabled={busy}
          onChange={(event) => setConfirmation(event.target.value)}
        />
      </div>
      {error && (
        <div className="alert alert--error" role="alert">
          {error}
        </div>
      )}
      {deleted && (
        <div className="alert alert--success" role="status">
          Données effacées :{" "}
          {Object.entries(deleted)
            .map(([key, count]) => `${count} ${DELETED_LABELS[key] ?? key}`)
            .join(", ")}
          .
        </div>
      )}
      <div className="form-actions form-actions--start">
        <button type="submit" className="button button--danger" disabled={!ready || busy}>
          {busy ? "Suppression..." : "Effacer définitivement"}
        </button>
      </div>
    </form>
  );
}
