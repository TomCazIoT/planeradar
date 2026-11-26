import * as L from "leaflet";
import { useEffect, useMemo } from "react";
import { Circle, MapContainer, Marker, TileLayer, Tooltip, useMap } from "react-leaflet";

import { TILE_ATTRIBUTION, TILE_URL } from "../config/map";
import type { Site } from "../api/sites";
import type { Passage, PassagePosition } from "../api/passages";
import "leaflet/dist/leaflet.css";

const DEFAULT_CENTER: L.LatLngExpression = [46.6, 2.4];

export interface AircraftMarkerData {
  id: number;
  latitude: number;
  longitude: number;
  label: string;
  heading?: number | null;
}

function createSiteIcon() {
  return L.divIcon({
    className: "site-marker",
    html: "<span></span>",
    iconSize: [16, 16],
    iconAnchor: [8, 8],
  });
}

function createAircraftIcon() {
  return L.divIcon({
    className: "aircraft-marker",
    html: "<span></span>",
    iconSize: [14, 14],
    iconAnchor: [7, 7],
  });
}

function FitBounds({ sites }: { sites: Site[] }) {
  const map = useMap();

  useEffect(() => {
    if (sites.length === 0) {
      return;
    }
    const bounds = L.latLngBounds(
      sites.map((site) => [site.latitude, site.longitude] as [number, number]),
    );
    map.fitBounds(bounds.pad(0.2), { maxZoom: 13 });
  }, [map, sites]);

  return null;
}

interface SitesMapProps {
  sites: Site[];
  aircraft?: AircraftMarkerData[];
  passages?: Passage[];
  onAircraftClick?: (id: number) => void;
}

function latestPosition(passage: Passage): PassagePosition | undefined {
  return passage.positions?.[passage.positions.length - 1];
}

export default function SitesMap({ sites, aircraft, passages, onAircraftClick }: SitesMapProps) {
  const siteIcon = useMemo(() => createSiteIcon(), []);
  const aircraftIcon = useMemo(() => createAircraftIcon(), []);

  const aircraftMarkers = useMemo<AircraftMarkerData[]>(() => {
    const markers = [...(aircraft ?? [])];
    for (const passage of passages ?? []) {
      const position = latestPosition(passage);
      if (position) {
        markers.push({
          id: passage.id,
          latitude: position.latitude,
          longitude: position.longitude,
          label: passage.callsign || passage.icao24,
          heading: position.heading_deg,
        });
      }
    }
    return markers;
  }, [aircraft, passages]);

  return (
    <div className="map-wrapper" role="region" aria-label="Carte des sites de surveillance">
      <MapContainer center={DEFAULT_CENTER} zoom={5} className="map" scrollWheelZoom={false}>
        <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} />
        {sites.map((site) => (
          <Marker
            key={site.id}
            position={[site.latitude, site.longitude]}
            icon={siteIcon}
            title={site.name}
          />
        ))}
        {sites.map((site) => (
          <Circle
            key={`circle-${site.id}`}
            center={[site.latitude, site.longitude]}
            radius={site.radius_m}
            pathOptions={{
              color: "#477FCE",
              weight: 1.5,
              fillColor: "#477FCE",
              fillOpacity: 0.08,
            }}
          />
        ))}
        {aircraftMarkers.map((item) => (
          <Marker
            key={`aircraft-${item.id}`}
            position={[item.latitude, item.longitude]}
            icon={aircraftIcon}
            title={item.label}
            eventHandlers={{
              click: () => onAircraftClick?.(item.id),
            }}
          >
            <Tooltip direction="top" offset={[0, -8]}>
              {item.label}
            </Tooltip>
          </Marker>
        ))}
        <FitBounds sites={sites} />
      </MapContainer>
    </div>
  );
}
