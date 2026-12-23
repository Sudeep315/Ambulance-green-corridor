import React, { useEffect, useRef } from 'react';
import L from 'leaflet';

const JUNCTION_COORDS = [
  [12.9177, 77.6238],
  [12.9225, 77.6380],
  [12.9121, 77.6446],
];

export default function BengaluruMap({ junctions = [], vehicles = [], corridors = [], dark = true }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);
  const tileLayerRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [12.9175, 77.6345],
      zoom: 15,
      zoomControl: true,
      attributionControl: false,
    });

    const tileUrl = dark
      ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
      : 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png';

    tileLayerRef.current = L.tileLayer(tileUrl, { maxZoom: 19 }).addTo(map);
    layerGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!mapRef.current || !tileLayerRef.current) return;
    const nextUrl = dark
      ? 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png'
      : 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png';
    tileLayerRef.current.setUrl(nextUrl);
  }, [dark]);

  useEffect(() => {
    const group = layerGroupRef.current;
    if (!group) return;
    group.clearLayers();

    const corridorActive = corridors.length > 0;

    // Base road corridor polyline
    L.polyline(JUNCTION_COORDS, {
      color: corridorActive ? '#10B981' : '#3B82F6',
      weight: corridorActive ? 8 : 5,
      opacity: corridorActive ? 0.9 : 0.55,
      dashArray: corridorActive ? null : '8 6',
    }).addTo(group);

    if (corridorActive) {
      L.polyline(JUNCTION_COORDS, {
        color: '#6EE7B7',
        weight: 2,
        opacity: 0.95,
      }).addTo(group);
    }

    // Junction markers
    junctions.forEach((j) => {
      const color = j.in_safe_fallback
        ? '#F59E0B'
        : j.emergency_priority
        ? '#10B981'
        : j.ns_light === 'GREEN'
        ? '#22C55E'
        : j.ns_light === 'YELLOW'
        ? '#EAB308'
        : '#EF4444';

      L.circleMarker([j.lat, j.lon], {
        radius: j.emergency_priority ? 16 : 12,
        color,
        weight: 3,
        fillColor: color,
        fillOpacity: 0.3,
      })
        .bindTooltip(
          `<div style="font-family:Inter,sans-serif;font-size:12px;">
            <strong>${j.junction_code} · ${j.junction_name}</strong><br/>
            Phase: ${j.current_phase} | OS: ${j.os_state}<br/>
            NS: ${j.ns_light} | EW: ${j.ew_light}
          </div>`,
          { direction: 'top' }
        )
        .addTo(group);
    });

    // Vehicles & ambulances
    vehicles.forEach((v) => {
      if (v.vtype === 'ambulance') {
        L.circleMarker([v.lat, v.lon], {
          radius: 9,
          color: '#FFFFFF',
          weight: 2,
          fillColor: '#EF4444',
          fillOpacity: 1,
        })
          .bindTooltip(`${v.vehicle_id} · ${v.speed_kmh} km/h`, { permanent: true, direction: 'right' })
          .addTo(group);
      } else {
        L.circleMarker([v.lat, v.lon], {
          radius: 3.5,
          color: '#93C5FD',
          weight: 1,
          fillColor: '#60A5FA',
          fillOpacity: 0.75,
        }).addTo(group);
      }
    });
  }, [junctions, vehicles, corridors]);

  return (
    <div className="relative w-full h-full min-h-[340px] rounded-xl overflow-hidden border border-slate-800/80">
      <div ref={containerRef} className="w-full h-full min-h-[340px]" />
      <div className="absolute top-3 left-3 z-[400] px-3 py-1.5 rounded-lg bg-slate-950/85 border border-slate-700/70 text-xs flex items-center gap-2 backdrop-blur-md">
        <span className={`w-2 h-2 rounded-full ${corridors.length > 0 ? 'bg-emerald-400 animate-ping' : 'bg-sky-400'}`} />
        <span className="font-semibold text-slate-100">Bengaluru Outer Ring Rd · Silk Board → HSR</span>
      </div>
    </div>
  );
}
