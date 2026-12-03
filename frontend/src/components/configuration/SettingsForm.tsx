import { useState, type FormEvent } from "react";

import {
  updateAppSettings,
  type EditableSettings,
  type SettingName,
  type SettingsResponse,
} from "../../api/system";
import { ApiError } from "../../api/client";

interface FieldDefinition {
  name: SettingName;
  label: string;
  help: string;
}

const GROUPS: { title: string; fields: FieldDefinition[] }[] = [
  {
    title: "Collecte",
    fields: [
      {
        name: "collection_interval_s",
        label: "Intervalle entre deux collectes",
        help: "Chaque collecte interroge OpenSky une fois par zone. Un intervalle court donne des tracés plus fins mais consomme plus de quota.",
      },
      {
        name: "collection_margin_m",
        label: "Marge autour des sites",
        help: "Distance interrogée au-delà du rayon : approches et départs, trajectoires. Une marge plus grande agrandit la zone interrogée.",
      },
    ],
  },
  {
    title: "Rétention",
    fields: [
      {
        name: "position_retention_days",
        label: "Positions et trajectoires des passages",
        help: "Au-delà, les positions des passages terminés sont supprimées (chaque nuit). Les passages et les statistiques sont conservés.",
      },
      {
        name: "unlinked_track_retention_minutes",
        label: "Points sans passage",
        help: "Positions d'aéronefs passés près d'un site sans y entrer, gardées le temps de les rattacher à un éventuel passage.",
      },
    ],
  },
  {
    title: "Sites",
    fields: [
      {
        name: "max_sites",
        label: "Nombre maximal de sites",
        help: "Chaque zone interrogée consomme du quota OpenSky à chaque collecte : à ajuster avec l'intervalle. Les sites non archivés comptent, actifs ou non ; baisser la limite n'en supprime aucun.",
      },
      {
        name: "default_site_radius_m",
        label: "Rayon des nouveaux sites",
        help: "Proposé à la création d'un site ; les sites existants ne changent pas.",
      },
    ],
  },
];

type FormValues = Record<SettingName, string>;

const SETTING_NAMES = GROUPS.flatMap((group) => group.fields.map((field) => field.name));

/** Valeurs des champs réglables uniquement (pas `updated_at` ni `updated_by`). */
function toFormValues(settings: EditableSettings): FormValues {
  return Object.fromEntries(
    SETTING_NAMES.map((name) => [name, settings[name] === null ? "" : String(settings[name])]),
  ) as FormValues;
}

function formatInteger(value: number): string {
  return value.toLocaleString("fr-FR");
}

interface SettingsFormProps {
  data: SettingsResponse;
  /** Nombre de zones interrogées à la dernière collecte (`null` : inconnu). */
  zones: number | null;
  onSaved: (data: SettingsResponse) => void;
}

/** Formulaire des réglages modifiables ; en lecture seule sans droits d'administration. */
export default function SettingsForm({ data, zones, onSaved }: SettingsFormProps) {
  const [values, setValues] = useState<FormValues>(() => toFormValues(data.settings));
  const [keepForever, setKeepForever] = useState(data.settings.position_retention_days === null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const readOnly = !data.can_edit;

  function parse(): Partial<EditableSettings> | null {
    const next: Record<string, number | null> = {};
    const problems: Record<string, string> = {};
    for (const name of Object.keys(values) as SettingName[]) {
      if (name === "position_retention_days" && keepForever) {
        next[name] = null;
        continue;
      }
      const bounds = data.bounds[name];
      const value = Number(values[name]);
      if (values[name].trim() === "" || !Number.isInteger(value)) {
        problems[name] = "Saisissez un nombre entier.";
      } else if (value < bounds.min || value > bounds.max) {
        problems[name] =
          `Entre ${formatInteger(bounds.min)} et ${formatInteger(bounds.max)} ${bounds.unit}.`;
      } else {
        next[name] = value;
      }
    }
    setErrors(problems);
    if (Object.keys(problems).length > 0) return null;
    const changes = Object.fromEntries(
      Object.entries(next).filter(([name, value]) => data.settings[name as SettingName] !== value),
    );
    return changes as Partial<EditableSettings>;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage(null);
    const changes = parse();
    if (changes === null) return;
    if (Object.keys(changes).length === 0) {
      setMessage({ tone: "success", text: "Aucune modification à enregistrer." });
      return;
    }
    setSaving(true);
    try {
      const saved = await updateAppSettings(changes);
      onSaved(saved);
      setValues(toFormValues(saved.settings));
      setMessage({
        tone: "success",
        text: "Réglages enregistrés. Ils s'appliquent sans redémarrage.",
      });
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
        text: error instanceof Error ? error.message : "Enregistrement impossible.",
      });
    } finally {
      setSaving(false);
    }
  }

  const interval = Number(values.collection_interval_s);
  const requestsPerDay =
    zones !== null && Number.isInteger(interval) && interval > 0
      ? Math.ceil(86_400 / interval) * zones
      : null;

  return (
    <form
      className="card settings-form"
      onSubmit={handleSubmit}
      aria-labelledby="settings-title"
      noValidate
    >
      <div className="card-header">
        <h2 id="settings-title">Réglages</h2>
        {data.settings.updated_by && (
          <span className="muted">
            Modifiés par {data.settings.updated_by} le{" "}
            {new Date(data.settings.updated_at).toLocaleString("fr-FR")}
          </span>
        )}
      </div>
      {readOnly && (
        <p className="field-help settings-readonly">
          Lecture seule : seuls les administrateurs peuvent modifier la configuration.
        </p>
      )}

      {GROUPS.map((group) => (
        <fieldset key={group.title} className="settings-group" disabled={readOnly || saving}>
          <legend>{group.title}</legend>
          {group.fields.map((field) => {
            const bounds = data.bounds[field.name];
            const isRetention = field.name === "position_retention_days";
            const errorId = `${field.name}-error`;
            return (
              <div key={field.name} className="field settings-field">
                <label htmlFor={field.name}>{field.label}</label>
                <div className="input-row settings-input">
                  <input
                    id={field.name}
                    type="number"
                    inputMode="numeric"
                    min={bounds.min}
                    max={bounds.max}
                    step={1}
                    value={values[field.name]}
                    disabled={isRetention && keepForever}
                    aria-invalid={Boolean(errors[field.name])}
                    aria-describedby={`${field.name}-help${errors[field.name] ? ` ${errorId}` : ""}`}
                    onChange={(event) =>
                      setValues((current) => ({ ...current, [field.name]: event.target.value }))
                    }
                  />
                  <span className="muted">{bounds.unit}</span>
                </div>
                {isRetention && (
                  <label className="settings-inline-check">
                    <input
                      type="checkbox"
                      checked={keepForever}
                      onChange={(event) => setKeepForever(event.target.checked)}
                    />
                    Conserver indéfiniment
                  </label>
                )}
                <span id={`${field.name}-help`} className="field-help">
                  {field.help} Valeur initiale :{" "}
                  {data.defaults[field.name] === null
                    ? "illimitée"
                    : `${formatInteger(data.defaults[field.name] as number)} ${bounds.unit}`}
                  .
                </span>
                {errors[field.name] && (
                  <span id={errorId} className="field-error">
                    {errors[field.name]}
                  </span>
                )}
                {field.name === "collection_interval_s" && requestsPerDay !== null && (
                  <span className="field-help">
                    Environ {formatInteger(requestsPerDay)} requêtes OpenSky par jour pour {zones}{" "}
                    zone{zones === 1 ? "" : "s"} interrogée{zones === 1 ? "" : "s"}. Comparez avec
                    le quota de votre compte OpenSky.
                  </span>
                )}
              </div>
            );
          })}
        </fieldset>
      ))}

      {message && (
        <div
          className={`alert ${message.tone === "error" ? "alert--error" : "alert--success"}`}
          role={message.tone === "error" ? "alert" : "status"}
        >
          {message.text}
        </div>
      )}
      {!readOnly && (
        <div className="form-actions">
          <button type="submit" className="button button--primary" disabled={saving}>
            {saving ? "Enregistrement..." : "Enregistrer les réglages"}
          </button>
        </div>
      )}
    </form>
  );
}
