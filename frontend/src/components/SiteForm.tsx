import { useState, type FormEvent } from "react";

import { ApiError, type ApiFieldErrors } from "../api/client";
import {
  createSite,
  searchAddresses,
  updateSite,
  type GeocodingResult,
  type Site,
  type SiteInput,
} from "../api/sites";
import SiteLocationPicker from "./SiteLocationPicker";

const QUICK_RADII = [500, 1000, 2000, 5000];

interface FieldErrorProps {
  errors: ApiFieldErrors;
  field: string;
}

function FieldError({ errors, field }: FieldErrorProps) {
  const message = errors[field]?.[0];
  return message ? <p className="field-error">{message}</p> : null;
}

interface SiteFormProps {
  site?: Site;
  /** Rayon proposé pour un nouveau site (réglages), en mètres. */
  defaultRadius?: number;
  onSaved: (site: Site) => void;
  onCancel: () => void;
}

export default function SiteForm({ site, defaultRadius = 1000, onSaved, onCancel }: SiteFormProps) {
  const [name, setName] = useState(site?.name ?? "");
  const [address, setAddress] = useState(site?.address ?? "");
  const [latitude, setLatitude] = useState<number | null>(site?.latitude ?? null);
  const [longitude, setLongitude] = useState<number | null>(site?.longitude ?? null);
  const [radius, setRadius] = useState(site?.radius_m ?? defaultRadius);
  const [isActive, setIsActive] = useState(site?.is_active ?? true);

  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<GeocodingResult[]>([]);
  const [searchMessage, setSearchMessage] = useState<string | null>(null);

  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<ApiFieldErrors>({});

  const handleSearch = async () => {
    const query = address.trim();
    if (query.length < 3) {
      setSearchMessage("Saisissez au moins 3 caractères pour rechercher une adresse.");
      setResults([]);
      return;
    }

    setSearching(true);
    setSearchMessage(null);
    setFormError(null);

    try {
      const found = await searchAddresses(query);
      setResults(found);
      if (found.length === 0) {
        setSearchMessage(
          "Aucune adresse trouvée. Précisez la saisie ou placez le point sur la carte.",
        );
      }
    } catch (error) {
      setResults([]);
      setSearchMessage(error instanceof Error ? error.message : "La recherche d'adresse a échoué.");
    } finally {
      setSearching(false);
    }
  };

  const selectResult = (result: GeocodingResult) => {
    setAddress(result.label.slice(0, 255));
    setLatitude(result.latitude);
    setLongitude(result.longitude);
    setResults([]);
    setSearchMessage(null);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFormError(null);

    const problems: ApiFieldErrors = {};
    if (!name.trim()) {
      problems.name = ["Le nom du site est obligatoire."];
    }
    if (!address.trim()) {
      problems.address = ["L'adresse est obligatoire."];
    }
    if (latitude === null || longitude === null) {
      problems.latitude = ["Choisissez une position sur la carte ou recherchez une adresse."];
    }
    if (!Number.isInteger(radius) || radius < 1) {
      problems.radius_m = ["Le rayon doit être un nombre entier supérieur ou égal à 1 mètre."];
    }

    if (Object.keys(problems).length > 0 || latitude === null || longitude === null) {
      setFieldErrors(problems);
      setFormError("Vérifiez les champs signalés.");
      return;
    }

    const input: SiteInput = {
      name: name.trim(),
      address: address.trim(),
      latitude,
      longitude,
      radius_m: radius,
      is_active: isActive,
    };

    setSaving(true);
    setFieldErrors({});

    try {
      const saved = site ? await updateSite(site.id, input) : await createSite(input);
      onSaved(saved);
    } catch (error) {
      if (error instanceof ApiError) {
        setFormError(error.message);
        setFieldErrors(error.fieldErrors ?? {});
      } else {
        setFormError("L'enregistrement du site a échoué.");
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="card site-form" onSubmit={handleSubmit} noValidate>
      <div className="card-header">
        <h2>{site ? "Modifier le site" : "Ajouter un site"}</h2>
      </div>

      {formError && (
        <div className="alert alert--error" role="alert">
          <p>{formError}</p>
        </div>
      )}

      <div className="form-grid">
        <div className="field">
          <label htmlFor="site-name">Nom du site</label>
          <input
            id="site-name"
            type="text"
            value={name}
            maxLength={120}
            onChange={(event) => setName(event.target.value)}
            placeholder="Domicile, bureau..."
          />
          <FieldError errors={fieldErrors} field="name" />
        </div>

        <div className="field">
          <label htmlFor="site-radius">Rayon de surveillance (mètres)</label>
          <input
            id="site-radius"
            type="number"
            min={1}
            step={50}
            value={radius}
            onChange={(event) => setRadius(Number(event.target.value))}
          />
          <div className="quick-values" aria-label="Valeurs de rayon rapides">
            {QUICK_RADII.map((value) => (
              <button
                key={value}
                type="button"
                className={radius === value ? "chip chip--selected" : "chip"}
                onClick={() => setRadius(value)}
              >
                {value} m
              </button>
            ))}
          </div>
          <FieldError errors={fieldErrors} field="radius_m" />
        </div>
      </div>

      <div className="field">
        <label htmlFor="site-address">Adresse</label>
        <div className="input-row">
          <input
            id="site-address"
            type="text"
            value={address}
            maxLength={255}
            onChange={(event) => setAddress(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                void handleSearch();
              }
            }}
            placeholder="1 rue de l'Exemple, 33000 Bordeaux"
          />
          <button
            type="button"
            className="button button--secondary"
            onClick={() => void handleSearch()}
            disabled={searching || address.trim().length < 3}
          >
            {searching ? "Recherche..." : "Rechercher"}
          </button>
        </div>
        <p className="field-help">
          Recherche fournie par Nominatim (OpenStreetMap). Vous pouvez aussi placer le point
          directement sur la carte.
        </p>
        <FieldError errors={fieldErrors} field="address" />
        {searchMessage && (
          <p className="field-help" role="status">
            {searchMessage}
          </p>
        )}
        {results.length > 0 && (
          <ul className="search-results" aria-label="Adresses proposées">
            {results.map((result) => (
              <li key={`${result.latitude}-${result.longitude}-${result.label}`}>
                <button type="button" onClick={() => selectResult(result)}>
                  {result.label}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="form-grid">
        <div className="field">
          <label htmlFor="site-latitude">Latitude</label>
          <input
            id="site-latitude"
            type="number"
            step="0.000001"
            min={-90}
            max={90}
            value={latitude ?? ""}
            onChange={(event) =>
              setLatitude(event.target.value === "" ? null : Number(event.target.value))
            }
          />
          <FieldError errors={fieldErrors} field="latitude" />
        </div>

        <div className="field">
          <label htmlFor="site-longitude">Longitude</label>
          <input
            id="site-longitude"
            type="number"
            step="0.000001"
            min={-180}
            max={180}
            value={longitude ?? ""}
            onChange={(event) =>
              setLongitude(event.target.value === "" ? null : Number(event.target.value))
            }
          />
          <FieldError errors={fieldErrors} field="longitude" />
        </div>
      </div>

      <SiteLocationPicker
        latitude={latitude}
        longitude={longitude}
        radiusM={radius}
        onChange={(nextLatitude, nextLongitude) => {
          setLatitude(nextLatitude);
          setLongitude(nextLongitude);
        }}
      />

      <div className="checkbox-row">
        <input
          id="site-active"
          type="checkbox"
          checked={isActive}
          onChange={(event) => setIsActive(event.target.checked)}
        />
        <label htmlFor="site-active">
          Site actif
          <span className="field-help">Seuls les sites actifs participent à la collecte.</span>
        </label>
      </div>

      <div className="form-actions">
        <button type="button" className="button button--secondary" onClick={onCancel}>
          Annuler
        </button>
        <button type="submit" className="button button--primary" disabled={saving}>
          {saving ? "Enregistrement..." : "Enregistrer"}
        </button>
      </div>
    </form>
  );
}
