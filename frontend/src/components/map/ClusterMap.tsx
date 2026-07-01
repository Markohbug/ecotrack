'use client';

import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

interface Cluster {
  cluster_geometry: Record<string, unknown>;
  report_count: number;
  waste_types: string[];
}

interface ClusterMapProps {
  clusters: Cluster[];
  center?: [number, number];
  zoom?: number;
}

function getColor(count: number): string {
  if (count >= 50) return '#dc2626';
  if (count >= 20) return '#ea580c';
  if (count >= 10) return '#d97706';
  if (count >= 5) return '#65a30d';
  return '#16a34a';
}

export default function ClusterMap({
  clusters,
  center = [6.5244, 3.3792],
  zoom = 11,
}: ClusterMapProps) {
  const mapRef = useRef<L.Map | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (containerRef.current && !mapRef.current) {
      mapRef.current = L.map(containerRef.current, {
        center,
        zoom,
        zoomControl: true,
      });

      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; <a href="https://openstreetmap.org">OSM</a>',
        maxZoom: 18,
      }).addTo(mapRef.current);
    }

    return () => {
      mapRef.current?.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    // Clear existing overlays (keep tile layer)
    map.eachLayer((layer) => {
      if (layer instanceof L.GeoJSON || layer instanceof L.Marker) {
        map.removeLayer(layer);
      }
    });

    clusters.forEach((cluster) => {
      const color = getColor(cluster.report_count);

      const geoLayer = L.geoJSON(cluster.cluster_geometry as any, {
        style: {
          color,
          weight: 2,
          fillColor: color,
          fillOpacity: 0.35,
        },
      });

      geoLayer.bindPopup(`
        <div style="font-family: system-ui; min-width: 180px;">
          <p style="font-weight: 700; font-size: 1.1rem; margin: 0 0 4px;">
            ${cluster.report_count} reports
          </p>
          <p style="margin: 0; color: #555;">
            ${cluster.waste_types.join(', ') || 'Mixed'}
          </p>
        </div>
      `);

      geoLayer.addTo(map);
    });

    // Fit bounds if we have data
    if (clusters.length > 0) {
      const bounds = L.geoJSON({
        type: 'FeatureCollection',
        features: clusters.map((c) => ({
          type: 'Feature',
          geometry: c.cluster_geometry,
          properties: {},
        })),
      } as any).getBounds();

      if (bounds.isValid()) {
        map.fitBounds(bounds, { padding: [40, 40], maxZoom: 14 });
      }
    }
  }, [clusters]);

  return <div ref={containerRef} className="w-full h-full rounded-xl" />;
}
