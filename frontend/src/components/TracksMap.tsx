import * as L from "leaflet";
import { useEffect, useMemo } from "react";
import {
  Circle,
  CircleMarker,
  MapContainer,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from "react-leaflet";
import { Link } from "react-router-dom";

import type { PassageTrack } from "../api/tracks";
import { TILE_ATTRIBUTION, TILE_URL } from "../config/map";
import { resolveCssColor } from "../utils/categories";
import { formatDateTime } from "../utils/format";
import { densityStyle, splitTrack } from "../utils/tracks";
import "leaflet/dist/leaflet.css";

export interface TracksMapSite {
  id: number;
  name: string;
  latitude: number;
  longitude: number;
  radius_m: number;
}

interface TracksMapProps {
  site: TracksMapSite;
  tracks: PassageTrack[];
  /** Libellé lisible de chaque catégorie. */
  categoryLabels: Record<string, string>;
  /** Couleur (token CSS) de chaque catégorie. */
  categoryColors: Record<string, string>;
  /**
   * Beaucoup de tracés (vue année) : pas d'info-bulle ni de survol par tracé.
   * L'épaisseur et l'opacité suivent toujours le nombre de tracés.
   */
  dense?: boolean;
}

/** Vue initiale : la zone de collecte autour du site (au moins 20 km de côté). */
const MIN_VIEW_SIZE_M = 20_000;

const HOVER_STYLE = { weight: 5, opacity: 1 };
const ESTIMATED_DASH = "4 6";

/** Recentre la carte quand le site change, sans la recréer ni suivre chaque période. */
function FitSite({ site }: { site: TracksMapSite }) {
  const map = useMap();
  const { id, latitude, longitude, radius_m: radius } = site;

  useEffect(() => {
    const size = Math.max(radius * 8, MIN_VIEW_SIZE_M);
    map.fitBounds(L.latLng(latitude, longitude).toBounds(size));
  }, [map, id, latitude, longitude, radius]);

  return null;
}

function TrackPopup({ track, categoryLabel }: { track: PassageTrack; categoryLabel: string }) {
  return (
    <Popup>
      <strong>{track.callsign || track.icao24}</strong>
      <br />
      {categoryLabel} · {formatDateTime(track.started_at)}
      <br />
      <Link to={`/passages/${track.passage_id}`}>Voir la fiche du passage</Link>
    </Popup>
  );
}

/**
 * Carte des trajectoires d'un site ; la couleur suit la catégorie d'aéronef.
 *
 * Rendu en canvas (`preferCanvas`) : plusieurs milliers de tracés restent
 * fluides. Le canvas ignore les classes CSS : les couleurs des tokens sont donc
 * lues une fois et passées en options Leaflet.
 */
export default function TracksMap({
  site,
  tracks,
  categoryLabels,
  categoryColors,
  dense = false,
}: TracksMapProps) {
  const center: L.LatLngExpression = [site.latitude, site.longitude];
  const colors = useMemo(
    () =>
      Object.fromEntries(
        Object.entries(categoryColors).map(([key, color]) => [key, resolveCssColor(color)]),
      ),
    [categoryColors],
  );
  const siteColor = useMemo(() => resolveCssColor("var(--color-primary)"), []);
  const baseStyle = densityStyle(tracks.length);
  // `interactive` n'est lu qu'à la création d'une couche : changer de mode les recrée.
  const mode = dense ? "dense" : "normal";

  // Mise en évidence au survol ; inutile en mode dense (pas d'interaction).
  const hoverHandlers = {
    mouseover: (event: L.LeafletMouseEvent) => (event.target as L.Path).setStyle(HOVER_STYLE),
    mouseout: (event: L.LeafletMouseEvent) => (event.target as L.Path).setStyle(baseStyle),
  };

  return (
    <div className="map-wrapper" role="region" aria-label={`Trajectoires autour de ${site.name}`}>
      <MapContainer
        center={center}
        zoom={11}
        className="map map--tracks"
        scrollWheelZoom={true}
        preferCanvas={true}
      >
        <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} />
        <Circle
          center={center}
          radius={site.radius_m}
          interactive={false}
          pathOptions={{ color: siteColor, weight: 1.5, fillColor: siteColor, fillOpacity: 0.08 }}
        />
        {tracks.map((track) => {
          const color = colors[track.category] ?? colors.unknown;
          const label = categoryLabels[track.category] ?? track.category;
          const popup = dense ? null : <TrackPopup track={track} categoryLabel={label} />;
          if (track.points.length === 1) {
            const [point] = track.points;
            return (
              <CircleMarker
                key={`${mode}-${track.passage_id}`}
                center={[point.latitude, point.longitude]}
                radius={dense ? 2 : 4}
                interactive={!dense}
                pathOptions={{
                  ...baseStyle,
                  color,
                  fillColor: color,
                  fillOpacity: baseStyle.opacity,
                }}
              >
                {popup}
              </CircleMarker>
            );
          }
          return splitTrack(track.points).map((segment, index) => (
            <Polyline
              key={`${mode}-${track.passage_id}-${index}`}
              positions={segment.points}
              interactive={!dense}
              eventHandlers={dense ? undefined : hoverHandlers}
              pathOptions={{
                ...baseStyle,
                color,
                dashArray: segment.estimated ? ESTIMATED_DASH : undefined,
                lineCap: "round",
                lineJoin: "round",
              }}
            >
              {popup}
            </Polyline>
          ));
        })}
        <FitSite site={site} />
      </MapContainer>
    </div>
  );
}
