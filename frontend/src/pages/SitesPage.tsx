import { Plus } from "lucide-react";
import { useState } from "react";

import {
  archiveSite,
  deleteSite,
  fetchSiteHistory,
  fetchSiteOptions,
  restoreSite,
  updateSite,
  type Site,
} from "../api/sites";
import SiteForm from "../components/SiteForm";
import { useAbortableRequest } from "../hooks/useAbortableRequest";
import SitesMap from "../components/SitesMap";
import StatusBadge from "../components/StatusBadge";
import { useSites } from "../hooks/useSites";

const RADIUS_FORMATTER = new Intl.NumberFormat("fr-FR");

function formatRadius(radiusM: number): string {
  return `${RADIUS_FORMATTER.format(radiusM)} m`;
}

function formatCoordinates(site: Site): string {
  return `${site.latitude.toFixed(4)}, ${site.longitude.toFixed(4)}`;
}

export default function SitesPage() {
  const { state, reload } = useSites({ includeArchived: true });
  const [editor, setEditor] = useState<{ site: Site | null } | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  // Rayon proposé aux nouveaux sites ; sans réponse, le formulaire garde 1 000 m.
  const optionsRequest = useAbortableRequest((signal) => fetchSiteOptions(signal), "options");
  const options = optionsRequest.status === "ready" ? optionsRequest.data : undefined;
  const defaultRadius = options?.default_site_radius_m;

  const allSites = state.status === "ready" ? state.sites : [];
  const sites = allSites.filter((site) => site.archived_at === null);
  const archivedSites = allSites.filter((site) => site.archived_at !== null);
  // Sans réponse des réglages, le serveur reste seul juge de la limite.
  const maxSites = options?.max_sites;
  const limitReached =
    maxSites !== undefined && state.status === "ready" && sites.length >= maxSites;

  const handleToggleActive = async (site: Site) => {
    setBusyId(site.id);
    setActionError(null);
    try {
      await updateSite(site.id, { is_active: !site.is_active });
      reload();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "La modification du site a échoué.");
    } finally {
      setBusyId(null);
    }
  };

  const handleRestore = async (site: Site) => {
    setBusyId(site.id);
    setActionError(null);
    try {
      await restoreSite(site.id);
      reload();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "Le désarchivage du site a échoué.");
    } finally {
      setBusyId(null);
    }
  };

  const handleArchive = async (site: Site) => {
    const confirmed = window.confirm(
      `Archiver « ${site.name} » ? Son historique de passages sera conservé.`,
    );
    if (!confirmed) {
      return;
    }

    setBusyId(site.id);
    setActionError(null);
    try {
      await archiveSite(site.id);
      if (editor?.site?.id === site.id) {
        setEditor(null);
      }
      reload();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "L'archivage du site a échoué.");
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (site: Site) => {
    setBusyId(site.id);
    setActionError(null);
    try {
      const history = await fetchSiteHistory(site.id);
      const confirmed = window.confirm(
        `Supprimer définitivement « ${site.name} » ?\n\n` +
          `Passages effacés : ${history.passages}. Points de trajectoire effacés : ` +
          `${history.track_points}.\n\nCette action est irréversible.`,
      );
      if (!confirmed) {
        return;
      }
      await deleteSite(site.id);
      if (editor?.site?.id === site.id) {
        setEditor(null);
      }
      reload();
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "La suppression du site a échoué.");
    } finally {
      setBusyId(null);
    }
  };

  const deleteButton = (site: Site) => (
    <button
      type="button"
      className="button button--danger"
      onClick={() => void handleDelete(site)}
      disabled={busyId === site.id}
      aria-label={`Supprimer définitivement ${site.name}`}
    >
      Supprimer
    </button>
  );

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Sites</h1>
          <p className="page-subtitle">
            Les lieux dont vous souhaitez suivre les passages d'aéronefs.
          </p>
        </div>
        <button
          type="button"
          className="button button--primary"
          onClick={() => setEditor({ site: null })}
          disabled={editor !== null || limitReached}
          aria-describedby={limitReached ? "site-limit" : undefined}
        >
          <Plus size={16} aria-hidden="true" />
          Ajouter un site
        </button>
      </header>

      {limitReached && (
        <p id="site-limit" className="muted" role="status">
          Limite de {maxSites} site{maxSites > 1 ? "s" : ""} atteinte. Archivez un site, ou{" "}
          {options?.can_change_limit
            ? "augmentez la limite dans la Configuration."
            : "demandez à un administrateur d'augmenter la limite."}
        </p>
      )}

      {editor && (
        <SiteForm
          key={editor.site?.id ?? "new"}
          site={editor.site ?? undefined}
          defaultRadius={defaultRadius}
          onSaved={() => {
            setEditor(null);
            reload();
          }}
          onCancel={() => setEditor(null)}
        />
      )}

      {actionError && (
        <div className="alert alert--error" role="alert">
          <p>{actionError}</p>
        </div>
      )}

      <section className="card" aria-labelledby="sites-map-title">
        <div className="card-header">
          <h2 id="sites-map-title">Carte des sites</h2>
        </div>
        <SitesMap sites={sites} />
        {state.status === "ready" && sites.length === 0 && (
          <p className="card-meta">Ajoutez un site pour voir son rayon de surveillance.</p>
        )}
      </section>

      <section className="card" aria-labelledby="sites-list-title">
        <div className="card-header">
          <h2 id="sites-list-title">Vos sites</h2>
          {state.status === "ready" && (
            <span className="muted">
              {sites.length} site{sites.length > 1 ? "s" : ""}
            </span>
          )}
        </div>

        {state.status === "loading" && (
          <p className="muted" role="status">
            Chargement des sites...
          </p>
        )}

        {state.status === "error" && (
          <div className="alert alert--error" role="alert">
            <p>{state.message}</p>
            <button type="button" className="button button--secondary" onClick={reload}>
              Réessayer
            </button>
          </div>
        )}

        {state.status === "ready" && sites.length === 0 && (
          <div>
            <p className="empty-state">Aucun site configuré pour le moment.</p>
            <p className="card-meta">
              Ajoutez une adresse pour commencer à surveiller le ciel autour de chez vous.
            </p>
          </div>
        )}

        {state.status === "ready" && sites.length > 0 && (
          <ul className="site-list">
            {sites.map((site) => (
              <li key={site.id} className="site-card">
                <div className="site-card-header">
                  <h3>{site.name}</h3>
                  <StatusBadge tone={site.is_active ? "positive" : "neutral"}>
                    {site.is_active ? "Actif" : "Inactif"}
                  </StatusBadge>
                </div>
                <p className="site-address">{site.address}</p>
                <dl className="site-meta">
                  <div>
                    <dt>Rayon</dt>
                    <dd>{formatRadius(site.radius_m)}</dd>
                  </div>
                  <div>
                    <dt>Position</dt>
                    <dd>{formatCoordinates(site)}</dd>
                  </div>
                </dl>
                <div className="site-actions">
                  <button
                    type="button"
                    className="button button--secondary"
                    onClick={() => setEditor({ site })}
                    disabled={busyId === site.id || editor !== null}
                  >
                    Modifier
                  </button>
                  <button
                    type="button"
                    className="button button--secondary"
                    onClick={() => void handleToggleActive(site)}
                    disabled={busyId === site.id}
                  >
                    {site.is_active ? "Désactiver" : "Activer"}
                  </button>
                  <button
                    type="button"
                    className="button button--secondary"
                    onClick={() => void handleArchive(site)}
                    disabled={busyId === site.id}
                  >
                    Archiver
                  </button>
                  {deleteButton(site)}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {archivedSites.length > 0 && (
        <section className="card" aria-labelledby="sites-archived-title">
          <div className="card-header">
            <h2 id="sites-archived-title">Sites archivés</h2>
            <span className="muted">
              {archivedSites.length} site{archivedSites.length > 1 ? "s" : ""}
            </span>
          </div>
          <p className="card-meta">
            Ils ne sont plus surveillés ; leur historique reste consultable.
          </p>
          <ul className="site-list">
            {archivedSites.map((site) => (
              <li key={site.id} className="site-card">
                <div className="site-card-header">
                  <h3>{site.name}</h3>
                  <StatusBadge tone="neutral">Archivé</StatusBadge>
                </div>
                <p className="site-address">{site.address}</p>
                <dl className="site-meta">
                  <div>
                    <dt>Rayon</dt>
                    <dd>{formatRadius(site.radius_m)}</dd>
                  </div>
                  <div>
                    <dt>Archivé le</dt>
                    <dd>{new Date(site.archived_at as string).toLocaleDateString("fr-FR")}</dd>
                  </div>
                </dl>
                <div className="site-actions">
                  <button
                    type="button"
                    className="button button--secondary"
                    aria-label={`Désarchiver ${site.name}`}
                    aria-describedby={limitReached ? "site-limit" : undefined}
                    onClick={() => void handleRestore(site)}
                    disabled={busyId === site.id || limitReached}
                  >
                    Désarchiver
                  </button>
                  {deleteButton(site)}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
