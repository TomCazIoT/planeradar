import { useState } from "react";

import { fetchCollectorStatus } from "../api/collector";
import { fetchAppSettings, type SettingsResponse } from "../api/system";
import ImportExportSection from "../components/configuration/ImportExportSection";
import OpenSkyCredentialsSection from "../components/configuration/OpenSkyCredentialsSection";
import ResetSection from "../components/configuration/ResetSection";
import SettingsForm from "../components/configuration/SettingsForm";
import { displayedData, useAbortableRequest } from "../hooks/useAbortableRequest";

function SystemInfo({ system }: { system: SettingsResponse["system"] }) {
  const rows: [string, string][] = [
    ["Version", system.app_version],
    ["Fuseau horaire", system.timezone],
    ["Accès OpenSky", system.opensky_configured ? "Configuré" : "Non configuré"],
    ["Tolérance de sortie (hystérésis)", `${system.exit_tolerance_m} m`],
    ["Délai avant interruption d'un passage", `${system.max_gap_seconds} s`],
    ["Vérification de l'intervalle de collecte", `toutes les ${system.collector_tick_s} s`],
    ["Base des aéronefs", system.aircraft_db_url],
  ];
  return (
    <section className="card" aria-labelledby="system-title">
      <div className="card-header">
        <h2 id="system-title">Paramètres système</h2>
      </div>
      <p className="muted">
        Fixés par le fichier <code>.env</code> ou le code ; un changement demande un redémarrage.
        Exception : les identifiants OpenSky, modifiables par un administrateur. Les secrets ne sont
        jamais affichés.
      </p>
      <dl className="settings-system">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export default function ConfigurationPage() {
  const [reloadToken, setReloadToken] = useState(0);
  const [statusToken, setStatusToken] = useState(0);
  const [saved, setSaved] = useState<SettingsResponse | null>(null);
  const settingsRequest = useAbortableRequest(
    (signal) => fetchAppSettings(signal),
    `settings-${reloadToken}-${statusToken}`,
  );
  const collectorRequest = useAbortableRequest(
    (signal) => fetchCollectorStatus(signal),
    "collector",
  );

  // Pendant un rechargement, les sections restent affichées (et leurs messages).
  const loaded = displayedData(settingsRequest);
  // La réponse d'un enregistrement prime sur la dernière lecture.
  const data =
    saved && loaded && saved.settings.updated_at >= loaded.settings.updated_at ? saved : loaded;
  const zones =
    collectorRequest.status === "ready" ? (collectorRequest.data.zones_requested ?? null) : null;

  // Relit « Accès OpenSky » sans recréer les formulaires ni effacer leurs messages.
  function refresh() {
    setSaved(null);
    setStatusToken((token) => token + 1);
  }

  function reload() {
    setSaved(null);
    setReloadToken((token) => token + 1);
  }

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Configuration</h1>
          <p className="page-subtitle">
            Collecte, conservation des données, sauvegarde et réinitialisation.
          </p>
        </div>
      </header>

      {settingsRequest.status === "error" && (
        <div className="alert alert--error" role="alert">
          <p>{settingsRequest.message}</p>
        </div>
      )}
      {!data && settingsRequest.status !== "error" && (
        <p className="muted">Chargement de la configuration...</p>
      )}

      {data && (
        <>
          <SettingsForm
            // Recréé seulement après un import ou une réinitialisation : un simple
            // enregistrement garde le formulaire (et son message de confirmation).
            key={reloadToken}
            data={data}
            zones={zones}
            onSaved={setSaved}
          />
          {data.can_edit && (
            <OpenSkyCredentialsSection key={`opensky-${reloadToken}`} onChanged={refresh} />
          )}
          <SystemInfo system={data.system} />
          {data.can_edit && (
            <>
              <ImportExportSection onImported={reload} />
              <ResetSection onReset={reload} />
            </>
          )}
        </>
      )}
    </>
  );
}
