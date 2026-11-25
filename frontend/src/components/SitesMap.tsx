import * as L from "leaflet";
import { useEffect, useMemo } from "react";
import { Circle, MapContainer, Marker, TileLayer, useMap } from "react-leaflet";

import { TILE_ATTRIBUTION, TILE_URL } from "../config/map";
import type { Site } from "../api/sites";
import "leaflet/dist/leaflet.css";

const DEFAULT_CENTER: L.LatLngExpression = [46.6, 2.4];

function createSiteIcon() {
  return L.divIcon({
    className: "site-marker",
    html: "<span></span>",
    iconSize: [16, 16],
    iconAnchor: [8, 8],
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
}

export default function SitesMap({ sites }: SitesMapProps) {
  const icon = useMemo(() => createSiteIcon(), []);

  return (
    <div className="map-wrapper" role="region" aria-label="Carte des sites de surveillance">
      <MapContainer center={DEFAULT_CENTER} zoom={5} className="map" scrollWheelZoom={false}>
        <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} />
        {sites.map((site) => (
          <Marker
            key={site.id}
            position={[site.latitude, site.longitude]}
            icon={icon}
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
        <FitBounds sites={sites} />
      </MapContainer>
    </div>
  );
}
