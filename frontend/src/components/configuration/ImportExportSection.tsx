import { useState } from "react";

import {
  fetchExport,
  importConfiguration,
  readExportFile,
  type ExportFile,
  type ImportMode,
  type ImportResult,
} from "../../api/system";

const SETTING_LABELS: Record<string, string> = {
  collection_interval_s: "Intervalle de collecte (s)",
  collection_margin_m: "Marge autour des sites (m)",
  default_site_radius_m: "Rayon des nouveaux sites (m)",
  position_retention_days: "Rétention des positions (jours)",
  unlinked_track_retention_minutes: "Points sans passage (min)",
  max_sites: "Nombre maximal de sites",
};

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

/** Déclenche le téléchargement d'un objet JSON. */
function downloadJson(data: unknown, filename: string) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function SiteList({ title, names }: { title: string; names: string[] }) {
  if (names.length === 0) return null;
  return (
    <div>
      <dt>{title}</dt>
      <dd>{names.join(", ")}</dd>
    </div>
  );
}

function ImportSummary({ result }: { result: ImportResult }) {
  const nothing =
    result.settings_changes.length === 0 &&
    result.sites_created.length === 0 &&
    result.sites_updated.length === 0 &&
    result.sites_archived.length === 0;
  if (nothing) return <p className="muted">Aucun changement : la configuration est identique.</p>;
  return (
    <dl className="import-summary">
      {result.settings_changes.length > 0 && (
        <div>
          <dt>Réglages modifiés</dt>
          <dd>
            <ul>
              {result.settings_changes.map((change) => (
                <li key={change.field}>
                  {SETTING_LABELS[change.field] ?? change.field} : {change.current ?? "illimitée"} →{" "}
                  {change.new ?? "illimitée"}
                </li>
              ))}
            </ul>
          </dd>
        </div>
      )}
      <SiteList title="Sites créés" names={result.sites_created} />
      <SiteList title="Sites mis à jour" names={result.sites_updated} />
      <SiteList title="Sites archivés (historique conservé)" names={result.sites_archived} />
      <SiteList title="Sites inchangés" names={result.sites_unchanged} />
    </dl>
  );
}

/** Export de la configuration et import avec aperçu. */
export default function ImportExportSection({ onImported }: { onImported: () => void }) {
  const [exportError, setExportError] = useState<string | null>(null);
  const [file, setFile] = useState<{ name: string; data: ExportFile } | null>(null);
  const [mode, setMode] = useState<ImportMode>("merge");
  const [includeSettings, setIncludeSettings] = useState(true);
  const [includeSites, setIncludeSites] = useState(true);
  const [preview, setPreview] = useState<ImportResult | null>(null);
  const [applied, setApplied] = useState<ImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const options = { mode, include_settings: includeSettings, include_sites: includeSites };

  function resetPreview() {
    setPreview(null);
    setApplied(null);
    setError(null);
  }

  async function handleExport() {
    setExportError(null);
    try {
      const data = await fetchExport();
      downloadJson(data, `airtracker-config-${new Date().toISOString().slice(0, 10)}.json`);
    } catch (exportFailure) {
      setExportError(errorMessage(exportFailure, "Export impossible."));
    }
  }

  async function handleFile(selected: File | undefined) {
    resetPreview();
    setFile(null);
    if (!selected) return;
    try {
      setFile({ name: selected.name, data: await readExportFile(selected) });
    } catch (readFailure) {
      setError(errorMessage(readFailure, "Fichier illisible."));
    }
  }

  async function run(dryRun: boolean) {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const result = await importConfiguration(file.data, options, dryRun);
      if (dryRun) {
        setPreview(result);
      } else {
        setApplied(result);
        setPreview(null);
        onImported();
      }
    } catch (importFailure) {
      setError(errorMessage(importFailure, "Import impossible."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card" aria-labelledby="transfer-title">
      <div className="card-header">
        <h2 id="transfer-title">Sauvegarde et transfert</h2>
      </div>
      <p className="muted">
        Le fichier d'export contient les réglages et les sites (adresses comprises). L'historique
        des passages n'en fait pas partie : sauvegardez-le avec la sauvegarde PostgreSQL.
      </p>
      <div className="form-actions form-actions--start">
        <button type="button" className="button button--secondary" onClick={handleExport}>
          Exporter la configuration
        </button>
      </div>
      {exportError && (
        <div className="alert alert--error" role="alert">
          {exportError}
        </div>
      )}

      <h3 className="settings-subtitle">Importer</h3>
      <div className="field">
        <label htmlFor="import-file">Fichier d'export AirTracker (.json)</label>
        <input
          id="import-file"
          type="file"
          accept="application/json,.json"
          onChange={(event) => void handleFile(event.target.files?.[0])}
        />
      </div>

      {file && (
        <>
          <fieldset className="settings-group" disabled={busy}>
            <legend>Mode d'import</legend>
            <label className="checkbox-row">
              <input
                type="radio"
                name="import-mode"
                checked={mode === "merge"}
                onChange={() => {
                  setMode("merge");
                  resetPreview();
                }}
              />
              <span>
                Ajouter
                <span className="field-help">
                  Crée les sites absents ; les sites existants de même nom ne changent pas.
                </span>
              </span>
            </label>
            <label className="checkbox-row">
              <input
                type="radio"
                name="import-mode"
                checked={mode === "replace"}
                onChange={() => {
                  setMode("replace");
                  resetPreview();
                }}
              />
              <span>
                Remplacer
                <span className="field-help">
                  Met à jour les sites de même nom et archive ceux absents du fichier (leur
                  historique est conservé).
                </span>
              </span>
            </label>
          </fieldset>
          <fieldset className="settings-group" disabled={busy}>
            <legend>Contenu à importer</legend>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={includeSettings}
                onChange={(event) => {
                  setIncludeSettings(event.target.checked);
                  resetPreview();
                }}
              />
              <span>Réglages</span>
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={includeSites}
                onChange={(event) => {
                  setIncludeSites(event.target.checked);
                  resetPreview();
                }}
              />
              <span>Sites ({file.data.sites.length} dans le fichier)</span>
            </label>
          </fieldset>
          <div className="form-actions form-actions--start">
            <button
              type="button"
              className="button button--secondary"
              disabled={busy || (!includeSettings && !includeSites)}
              onClick={() => void run(true)}
            >
              Prévisualiser l'import
            </button>
          </div>
        </>
      )}

      {error && (
        <div className="alert alert--error" role="alert">
          {error}
        </div>
      )}

      {preview && (
        <div className="import-preview" aria-live="polite">
          <h3 className="settings-subtitle">Aperçu : rien n'est encore modifié</h3>
          <ImportSummary result={preview} />
          <div className="form-actions form-actions--start">
            <button
              type="button"
              className="button button--primary"
              disabled={busy}
              onClick={() => void run(false)}
            >
              Appliquer l'import
            </button>
          </div>
        </div>
      )}

      {applied && (
        <div className="alert alert--success" role="status">
          <div>
            <strong>Import appliqué.</strong>
            <ImportSummary result={applied} />
          </div>
        </div>
      )}
    </section>
  );
}
