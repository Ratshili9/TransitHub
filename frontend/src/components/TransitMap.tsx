import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import type { LiveTrip } from "../lib/types";

/* ------------------------------------------------------------------ */
/* TransitMap — shared Leaflet map for passenger, driver & operator.   */
/* Tiles: CARTO Voyager (free demo tiles), automatic OSM fallback.     */
/* Route lines + stop pins + live bus pills. Always pair with a list.  */
/* ------------------------------------------------------------------ */

export interface MapRoute {
  id: string;
  path: [number, number][];
  color: string;
  faded?: boolean;
}

export interface MapStop {
  stop_id: string;
  name: string;
  lat: number;
  lng: number;
  eta_minutes?: number | null;
  order?: number;
  color?: string;
}

export interface TransitMapProps {
  routes?: MapRoute[];
  stops?: MapStop[];
  trips?: LiveTrip[];
  selectedTripId?: string | null;
  selectedRouteId?: string | null;
  onSelectTrip?: (tripId: string) => void;
  onSelectStop?: (stopId: string) => void;
  /** What the camera should frame. Default "routes". */
  fit?: "routes" | "selected" | "trips";
  interactive?: boolean;
  className?: string;
  rounded?: boolean;
  compact?: boolean;
  showLegend?: boolean;
}

// v0.2 tiles: Esri World Street Map (free, no key, reliable from SA; {z}/{y}/{x} scheme).
// OSM's public tile servers rate-limit/block busy demo IPs (tiny 103-byte responses), so
// they are only a fallback. CARTO's demo tiles now require an API key and are not used.
// Tile failure is non-fatal: route lines, stop pins and bus pills still render on the
// plain map background. For production, plug in your own licensed tile provider/key.
const TILE_ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}";
const TILE_OSM = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const ATTRIBUTION =
  'Tiles &copy; <a href="https://www.esri.com/" target="_blank" rel="noreferrer">Esri</a> &mdash; Esri, HERE, Garmin, &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors';

const BUS_SVG =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 6v6"/><path d="M15 6v6"/><path d="M2 12h19.6"/><path d="M18 18h3s.5-1.7.8-2.8c.1-.4.2-.8.2-1.2 0-.4-.1-.8-.2-1.2l-1.4-5C20.1 6.8 19.1 6 18 6H4a2 2 0 0 0-2 2v10h3"/><circle cx="7" cy="18" r="2"/><path d="M9 18h5"/><circle cx="16" cy="18" r="2"/></svg>';

function esc(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] || c));
}

export default function TransitMap({
  routes = [],
  stops = [],
  trips = [],
  selectedTripId = null,
  selectedRouteId = null,
  onSelectTrip,
  onSelectStop,
  fit = "routes",
  interactive = true,
  className = "",
  rounded = true,
  compact = false,
  showLegend = true,
}: TransitMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layersRef = useRef<{ routes: L.LayerGroup; stops: L.LayerGroup; trips: L.LayerGroup } | null>(null);
  const routeSigRef = useRef("");
  const stopSigRef = useRef("");
  const callbacksRef = useRef({ onSelectTrip, onSelectStop });
  callbacksRef.current = { onSelectTrip, onSelectStop };

  // ---- init once ----
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const map = L.map(el, {
      zoomControl: false,
      attributionControl: true,
      scrollWheelZoom: interactive,
      dragging: interactive,
      touchZoom: interactive,
      doubleClickZoom: interactive,
      boxZoom: false,
      keyboard: interactive,
      zoomSnap: 0.25,
      wheelPxPerZoomLevel: 100,
      minZoom: 5,
      maxZoom: 17,
    });
    // Limpopo first: start over Polokwane; fitBounds then frames the actual routes/stops.
    map.setView([-23.9045, 29.4689], 11);
    if (interactive) {
      L.control.zoom({ position: "bottomright" }).addTo(map);
    }

    const tiles = L.tileLayer(TILE_ESRI, {
      maxZoom: 19,
      attribution: ATTRIBUTION,
      crossOrigin: true,
    });
    let fellBack = false;
    tiles.on("tileerror", () => {
      if (fellBack) return;
      fellBack = true;
      tiles.setUrl(TILE_OSM);
    });
    tiles.addTo(map);

    const routeLayer = L.layerGroup().addTo(map);
    const stopLayer = L.layerGroup().addTo(map);
    const tripLayer = L.layerGroup().addTo(map);

    layersRef.current = { routes: routeLayer, stops: stopLayer, trips: tripLayer };
    mapRef.current = map;
    routeSigRef.current = "";
    stopSigRef.current = "";

    const ro = new ResizeObserver(() => {
      map.invalidateSize({ animate: false });
    });
    ro.observe(el);
    const t = window.setTimeout(() => map.invalidateSize({ animate: false }), 220);

    return () => {
      window.clearTimeout(t);
      ro.disconnect();
      map.remove();
      mapRef.current = null;
      layersRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // keep interactivity in sync without rebuilding the map
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (interactive) {
      map.dragging.enable();
      map.touchZoom.enable();
      map.doubleClickZoom.enable();
      map.scrollWheelZoom.enable();
      map.keyboard.enable();
    } else {
      map.dragging.disable();
      map.touchZoom.disable();
      map.doubleClickZoom.disable();
      map.scrollWheelZoom.disable();
      map.keyboard.disable();
    }
  }, [interactive]);

  // ---- routes layer ----
  useEffect(() => {
    const layers = layersRef.current;
    if (!layers) return;
    const sig = routes.map((r) => `${r.id}:${r.color}:${r.path.length}:${r.faded ? 1 : 0}`).join("|") + `#${selectedRouteId || ""}`;
    if (sig === routeSigRef.current) return;
    routeSigRef.current = sig;
    layers.routes.clearLayers();
    for (const r of routes) {
      if (!r.path || r.path.length < 2) continue;
      const faded = r.faded || (selectedRouteId ? r.id !== selectedRouteId : false);
      L.polyline(r.path, {
        color: "#ffffff",
        weight: 9,
        opacity: faded ? 0.32 : 0.92,
        lineCap: "round",
        lineJoin: "round",
        interactive: false,
      }).addTo(layers.routes);
      L.polyline(r.path, {
        color: r.color,
        weight: 5,
        opacity: faded ? 0.26 : 0.96,
        lineCap: "round",
        lineJoin: "round",
        interactive: false,
      }).addTo(layers.routes);
    }
  }, [routes, selectedRouteId]);

  // ---- stops layer ----
  useEffect(() => {
    const layers = layersRef.current;
    if (!layers) return;
    const showAllLabels = stops.length <= 9 || !!selectedRouteId;
    const sig =
      stops
        .map((s) => `${s.stop_id}:${s.name}:${s.eta_minutes ?? ""}:${s.order ?? ""}:${s.color ?? ""}`)
        .join("|") + `#${showAllLabels ? (selectedRouteId || "all") : "none"}`;
    if (sig === stopSigRef.current) return;
    stopSigRef.current = sig;
    layers.stops.clearLayers();

    const total = stops.length;
    for (const s of stops) {
      if (!Number.isFinite(s.lat) || !Number.isFinite(s.lng)) continue;
      const color = s.color || "#0E6B4F";
      const major = s.order === 0 || s.order === total - 1;
      const showLabel = showAllLabels || stops.length <= 4;
      const eta = typeof s.eta_minutes === "number" ? ` · ${Math.max(0, Math.round(s.eta_minutes))} min` : "";
      const html = `<div class="th-stop-marker"><div class="th-stop-pin ${major ? "is-major" : ""}" style="--stop-color:${esc(
        color
      )}"></div>${showLabel ? `<div class="th-stop-label">${esc(s.name)}${eta ? `<span class="th-stop-label--eta">${esc(eta)}</span>` : ""}</div>` : ""}</div>`;
      const icon = L.divIcon({ html, className: "th-div-icon", iconSize: [0, 0], iconAnchor: [0, 0] });
      const marker = L.marker([s.lat, s.lng], {
        icon,
        interactive: !!onSelectStop,
        keyboard: false,
        title: s.name,
      });
      if (onSelectStop) {
        marker.on("click", () => callbacksRef.current.onSelectStop?.(s.stop_id));
      }
      marker.addTo(layers.stops);
    }
    // onSelectStop is read through callbacksRef so inline handlers don't rebuild markers on every render.
  }, [stops, selectedRouteId]);

  // ---- trips layer (redrawn on every live tick) ----
  useEffect(() => {
    const layers = layersRef.current;
    if (!layers) return;
    layers.trips.clearLayers();
    for (const t of trips) {
      if (!Number.isFinite(t.lat) || !Number.isFinite(t.lng)) continue;
      const selected = t.trip_id === selectedTripId;
      const html = `<div class="th-bus-pin ${selected ? "is-selected" : ""} ${t.status === "suspended" ? "is-suspended" : ""}" style="--route-color:${esc(
        t.route_color
      )}" role="button" aria-label="${esc(`${t.bus_label} on ${t.route_code}, ${t.next_stop ? `next stop ${t.next_stop.name}` : "at destination"}`)}"><span class="th-bus-pin__icon">${BUS_SVG}</span><span>${esc(
        t.route_code
      )}</span></div>`;
      const icon = L.divIcon({ html, className: "th-div-icon", iconSize: [0, 0], iconAnchor: [0, 0] });
      const marker = L.marker([t.lat, t.lng], {
        icon,
        keyboard: false,
        title: `${t.bus_label} · ${t.route_code} · ${t.route_name}`,
        zIndexOffset: selected ? 1000 : 100,
      });
      marker.on("click", () => callbacksRef.current.onSelectTrip?.(t.trip_id));
      marker.addTo(layers.trips);
    }
  }, [trips, selectedTripId]);

  // ---- camera: frame routes / selection when the framing inputs change ----
  const fitSig =
    `${fit}|${selectedRouteId || ""}|${fit === "selected" ? selectedTripId || "" : ""}|` +
    routes.map((r) => r.id).join(",") +
    "|" +
    (fit === "routes" ? `${stops.length}|${trips.length}` : "");
  const fitInputsRef = useRef({ routes, stops, trips, selectedRouteId, selectedTripId, fit });
  fitInputsRef.current = { routes, stops, trips, selectedRouteId, selectedTripId, fit };

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const { routes: rs, stops: ss, trips: ts, selectedRouteId: srid, selectedTripId: stid, fit: mode } = fitInputsRef.current;
    const points: [number, number][] = [];
    if (mode === "selected" && srid) {
      const route = rs.find((r) => r.id === srid);
      if (route) points.push(...route.path);
      else rs.forEach((r) => points.push(...r.path));
    } else if (mode === "selected" && stid) {
      const trip = ts.find((t) => t.trip_id === stid);
      if (trip) points.push([trip.lat, trip.lng]);
      else rs.forEach((r) => points.push(...r.path));
    } else {
      rs.forEach((r) => points.push(...r.path));
      ss.forEach((s) => points.push([s.lat, s.lng]));
      ts.forEach((t) => points.push([t.lat, t.lng]));
    }
    if (!points.length) return;
    const bounds = L.latLngBounds(points);
    let timer: number | undefined;
    if (bounds.isValid()) {
      timer = window.setTimeout(() => {
        // Guard: the map instance may have been removed/recreated (StrictMode or navigation).
        if (mapRef.current !== map || !map.getContainer().isConnected) return;
        try {
          map.invalidateSize({ animate: false });
          map.fitBounds(bounds, {
            padding: compact ? [18, 18] : [30, 30],
            maxZoom: mode === "selected" && stid ? 13.75 : 13.5,
            animate: false,
          });
        } catch {
          /* map was torn down mid-frame — harmless */
        }
      }, 80);
    }
    return () => {
      if (timer !== undefined) window.clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fitSig]);

  // selecting a bus from the list pans to it (without changing zoom) on overview maps
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedTripId || fit === "selected") return;
    const trip = trips.find((t) => t.trip_id === selectedTripId);
    if (trip) map.panTo([trip.lat, trip.lng], { animate: true, duration: 0.6 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedTripId]);

  const empty = routes.length === 0 && trips.length === 0;

  return (
    <div className={`th-map ${rounded ? "th-map--rounded" : ""} ${className}`.trim()}>
      <div ref={containerRef} className="th-map__canvas" style={{ position: "absolute", inset: 0 }} />
      {empty && (
        <div className="th-map__fallback">
          <strong>No live buses to show right now</strong>
          <span>Check the route list for scheduled buses.</span>
        </div>
      )}
      {showLegend && !empty && (
        <div className="th-map__chip" aria-hidden="true">
          <span className="live-dot" /> Demo · buses simulated
        </div>
      )}
    </div>
  );
}
