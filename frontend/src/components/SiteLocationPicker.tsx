import * as L from "leaflet";
import { useEffect, useMemo } from "react";
import { Circle, MapContainer, Marker, TileLayer, useMap, useMapEvents } from "react-leaflet";

import { TILE_ATTRIBUTION, TILE_URL } from "../config/map";
import "leaflet/dist/leaflet.css";

const DEFAULT_CENTER: L.LatLngExpression = [46.6, 2.4];

function createPickerIcon() {
  return L.divIcon({
    className: "site-marker site-marker--selected",
    html: "<span></span>",
    iconSize: [18, 18],
    iconAnchor: [9, 9],
  });
}

function ClickHandler({ onPick }: { onPick: (latitude: number, longitude: number) => void }) {
  useMapEvents({
    click(event) {
      onPick(event.latlng.lat, event.latlng.lng);
    },
  });
  return null;
}

function Recenter({ latitude, longitude }: { latitude: number | null; longitude: number | null }) {
  const map = useMap();

  useEffect(() => {
    if (latitude === null || longitude === null) {
      return;
    }
    map.setView([latitude, longitude], Math.max(map.getZoom(), 13));
  }, [map, latitude, longitude]);

  return null;
}

interface SiteLocationPickerProps {
  latitude: number | null;
  longitude: number | null;
  radiusM: number;
  onChange: (latitude: number, longitude: number) => void;
}

export default function SiteLocationPicker({
  latitude,
  longitude,
  radiusM,
  onChange,
}: SiteLocationPickerProps) {
  const icon = useMemo(() => createPickerIcon(), []);
  const position: L.LatLngExpression | null =
    latitude === null || longitude === null ? null : [latitude, longitude];

  return (
    <div className="map-wrapper" role="region" aria-label="Position du site sur la carte">
      <MapContainer
        center={position ?? DEFAULT_CENTER}
        zoom={position ? 13 : 5}
        className="map map--picker"
        scrollWheelZoom={false}
      >
        <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} />
        <ClickHandler onPick={onChange} />
        {position && (
          <>
            <Marker
              position={position}
              icon={icon}
              draggable
              eventHandlers={{
                dragend(event) {
                  const marker = event.target as L.Marker;
                  const next = marker.getLatLng();
                  onChange(next.lat, next.lng);
                },
              }}
            />
            <Circle
              center={position}
              radius={radiusM}
              pathOptions={{
                color: "#477FCE",
                weight: 1.5,
                fillColor: "#477FCE",
                fillOpacity: 0.08,
              }}
            />
            <Recenter latitude={latitude} longitude={longitude} />
          </>
        )}
      </MapContainer>
      <p className="map-help">
        Cliquez sur la carte ou déplacez le repère pour ajuster la position.
      </p>
    </div>
  );
}
