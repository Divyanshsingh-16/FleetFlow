import { InjectionToken, Injectable } from '@angular/core';
import * as L from 'leaflet';
import { environment } from '../../environments/environment';

export interface MapPoint {
  lat: number;
  lng: number;
}

export interface MapMarker extends MapPoint {
  id?: string;
  label?: string;
  popup?: string;
  color?: string;
}

export interface MapOptions {
  center?: MapPoint;
  zoom?: number;
  fitMarkers?: boolean;
}

export interface MapHandle {
  setMarkers(markers: MapMarker[]): void;
  setRoute(points: MapPoint[]): void;
  setView(center: MapPoint, zoom?: number): void;
  resize(): void;
  destroy(): void;
}

export abstract class MapProvider {
  abstract readonly name: string;
  abstract isConfigured(): boolean;
  abstract create(element: HTMLElement, options: MapOptions): MapHandle;
}

@Injectable()
export class LeafletMapProvider extends MapProvider {
  readonly name = 'leaflet';

  isConfigured(): boolean {
    return true;
  }

  create(element: HTMLElement, options: MapOptions): MapHandle {
    const center = options.center ?? { lat: 39.5, lng: -98.35 };
    const map = L.map(element, { zoomControl: true }).setView([center.lat, center.lng], options.zoom ?? 4);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);

    const markerLayer = L.layerGroup().addTo(map);
    let routeLine: L.Polyline | null = null;
    let destroyed = false;
    let resizeTimer: ReturnType<typeof setTimeout> | null = null;

    const resize = () => {
      if (destroyed) return;
      if (resizeTimer) clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => {
        if (!destroyed) map.invalidateSize();
      }, 50);
    };

    const handle: MapHandle = {
      setMarkers(markers) {
        markerLayer.clearLayers();
        const bounds: L.LatLngBounds[] = [];
        for (const marker of markers) {
          const circle = L.circleMarker([marker.lat, marker.lng], {
            radius: 8,
            weight: 2,
            color: '#ffffff',
            fillColor: marker.color ?? '#2563eb',
            fillOpacity: 1,
          }).addTo(markerLayer);
          if (marker.popup || marker.label) circle.bindPopup(marker.popup ?? marker.label ?? '');
          bounds.push(L.latLngBounds([marker.lat, marker.lng], [marker.lat, marker.lng]));
        }
        if (options.fitMarkers !== false && bounds.length > 0) {
          const group = L.featureGroup(markerLayer.getLayers() as L.Layer[]);
          if (group.getBounds().isValid()) map.fitBounds(group.getBounds().pad(0.25));
        }
        resize();
      },
      setRoute(points) {
        if (routeLine) {
          map.removeLayer(routeLine);
          routeLine = null;
        }
        if (points.length > 1) {
          routeLine = L.polyline(
            points.map((p) => [p.lat, p.lng] as L.LatLngTuple),
            { color: '#2563eb', weight: 4, opacity: 0.8 },
          ).addTo(map);
        }
        resize();
      },
      setView(nextCenter, zoom) {
        map.setView([nextCenter.lat, nextCenter.lng], zoom ?? map.getZoom());
      },
      resize,
      destroy() {
        destroyed = true;
        if (resizeTimer) clearTimeout(resizeTimer);
        map.remove();
      },
    };
    resize();
    return handle;
  }
}

/** Placeholder for commercial providers that require an API key/SDK. */
export class ExternalMapProvider extends MapProvider {
  constructor(readonly name: string) {
    super();
  }

  isConfigured(): boolean {
    return !!environment.mapsApiKey;
  }

  create(): MapHandle {
    throw new Error(
      `${this.name} maps provider is not configured. Set MAPS_API_KEY and implement the provider adapter, or use MAP_PROVIDER=leaflet.`,
    );
  }
}

export const MAP_PROVIDER = new InjectionToken<MapProvider>('MAP_PROVIDER', {
  providedIn: 'root',
  factory: () =>
    environment.mapProvider === 'leaflet'
      ? new LeafletMapProvider()
      : new ExternalMapProvider(environment.mapProvider),
});
