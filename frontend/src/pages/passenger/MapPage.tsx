import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import type { CSSProperties } from "react";
import {
  ArrowRight,
  Bus,
  BusFront,
  ChevronRight,
  Flag,
  Info,
  MapPin,
  Star,
  Ticket,
  TriangleAlert,
  UserRound,
  X,
} from "lucide-react";
import {
  Badge,
  CrowdingPill,
  ErrorState,
  LiveDot,
  RouteBadge,
  SegmentedControl,
  Skeleton,
  Spinner,
} from "../../components/ui";
import TransitMap from "../../components/TransitMap";
import type { MapRoute, MapStop } from "../../components/TransitMap";
import ReportSheet from "../../components/ReportSheet";
import { api } from "../../lib/api";
import { crowdingInfo, formatEta } from "../../lib/format";
import { useDocumentTitle, useLive, usePolling } from "../../lib/hooks";
import type { DriverPublic, LiveTrip, Operator, RouteDetail, RouteKind, RouteSummary } from "../../lib/types";
import "./MapPage.css";

type MapFilter = RouteKind;

interface MapData {
  routes: RouteSummary[];
  details: Record<string, RouteDetail>;
  failed: number;
}

const FILTER_OPTIONS = [
  { value: "local" as MapFilter, label: "Local", icon: <Bus size={14} aria-hidden="true" /> },
  { value: "long_distance" as MapFilter, label: "Long-distance", icon: <BusFront size={14} aria-hidden="true" /> },
];

interface OperatorInfo {
  id: string;
  name: string;
  tagline?: string;
  color: string;
  since?: number | null;
  operating_area?: string;
  rating?: number | null;
}

function initials(name: string): string {
  const parts = String(name ?? "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (parts.length === 0) return "?";
  return parts
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("");
}

/** A driver is "unassigned" when the API sends no id or the placeholder name. */
function normaliseDriver(driver: DriverPublic | null | undefined): DriverPublic | null {
  if (!driver) return null;
  const id = String(driver.id ?? "").trim();
  const name = String(driver.name ?? "").trim();
  if (!id || !name || name.toLowerCase() === "unassigned") return null;
  return driver;
}

function ratingText(value: number | null | undefined): string | null {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(1) : null;
}

function driverYearsLabel(years: number | null | undefined): string | null {
  if (typeof years !== "number" || !Number.isFinite(years)) return null;
  const n = Math.max(0, Math.round(years));
  if (n === 0) return "New driver";
  return `Driving for ${n} ${n === 1 ? "year" : "years"}`;
}

/** Load every route with its path/stops so the map can draw all route lines. */
async function loadMapData(): Promise<MapData> {
  const res = await api.getRoutes();
  const routes = res.routes ?? [];
  const entries = await Promise.all(
    routes.map(async (r) => {
      try {
        return { route: r, detail: await api.getRoute(r.id) };
      } catch {
        return { route: r, detail: null as RouteDetail | null };
      }
    })
  );
  const details: Record<string, RouteDetail> = {};
  let failed = 0;
  for (const e of entries) {
    if (e.detail) details[e.route.id] = e.detail;
    else failed += 1;
  }
  if (routes.length > 0 && Object.keys(details).length === 0) {
    throw new Error("We couldn't load route details right now. Check your connection and try again.");
  }
  return { routes, details, failed };
}

function tripNextText(t: LiveTrip): string {
  if (t.next_stop) {
    const eta = formatEta(t.next_stop.eta_minutes);
    return `Next stop ${t.next_stop.name}, ${eta === "Due" ? "due now" : `in ${eta}`}`;
  }
  return t.current_stop ? `At ${t.current_stop.name}, at the end of the line` : "At destination";
}

function MapListSkeleton() {
  return (
    <div className="map-list map-list--skeleton" aria-hidden="true">
      {[0, 1, 2].map((i) => (
        <div key={i} className="map-chip map-chip--skeleton">
          <div className="row between">
            <Skeleton width={44} height={24} radius={9} />
            <Skeleton width={46} height={14} />
          </div>
          <Skeleton width="82%" height={13} />
          <div className="row between">
            <Skeleton width={42} height={20} radius={8} />
            <Skeleton width={84} height={20} radius={99} />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function MapPage() {
  useDocumentTitle("Live map");
  const [params, setParams] = useSearchParams();
  const routeParam = params.get("route");

  const [filter, setFilter] = useState<MapFilter>("local");
  // `openTripId` drives the detail card; `selectedTripId` drives the map highlight + pan.
  // They differ for a moment when the sheet first expands so the pan happens on the resized map.
  const [openTripId, setOpenTripId] = useState<string | null>(null);
  const [selectedTripId, setSelectedTripId] = useState<string | null>(null);
  const [routeNotice, setRouteNotice] = useState<string | null>(null);
  const appliedParamRef = useRef<string | null>(null);
  const panTimerRef = useRef<number | null>(null);
  const [reportTrip, setReportTrip] = useState<LiveTrip | null>(null);
  const [reportOpen, setReportOpen] = useState(false);

  const clearPanTimer = useCallback(() => {
    if (panTimerRef.current !== null) {
      window.clearTimeout(panTimerRef.current);
      panTimerRef.current = null;
    }
  }, []);

  useEffect(() => clearPanTimer, [clearPanTimer]);

  /** Show a bus's card straight away, then highlight/pan the map once the sheet has resized. */
  const selectTrip = useCallback(
    (id: string) => {
      clearPanTimer();
      setOpenTripId(id);
      if (openTripId !== null) {
        // The sheet is already tall, so the map won't resize — pan right away.
        setSelectedTripId(id);
        return;
      }
      setSelectedTripId(null);
      panTimerRef.current = window.setTimeout(() => {
        panTimerRef.current = null;
        setSelectedTripId(id);
      }, 180);
    },
    [openTripId, clearPanTimer]
  );

  const closeTrip = useCallback(() => {
    clearPanTimer();
    setOpenTripId(null);
    setSelectedTripId(null);
  }, [clearPanTimer]);

  const detailsPoll = usePolling<MapData>(loadMapData, 5000);
  const livePoll = useLive(2000);

  const mapData = detailsPoll.data;
  const live = livePoll.live;
  const allRoutes = useMemo<RouteSummary[]>(() => mapData?.routes ?? [], [mapData]);
  const detailMap = mapData?.details ?? null;

  const routesReady = mapData !== null;
  const liveReady = live !== null;
  const fatalError = !routesReady && !liveReady ? detailsPoll.error ?? livePoll.error : null;
  const initialLoading = !routesReady && !liveReady && !fatalError;

  /* ---- Apply ?route= (preselect a bus on that route and switch the filter) ---- */
  useEffect(() => {
    if (!routeParam) {
      appliedParamRef.current = null;
      setRouteNotice(null);
      return;
    }
    if (!routesReady) return;
    if (appliedParamRef.current === routeParam) return;

    const target = allRoutes.find((r) => r.id === routeParam);
    if (!target) {
      appliedParamRef.current = routeParam;
      clearPanTimer();
      setFilter("local");
      setOpenTripId(null);
      setSelectedTripId(null);
      setRouteNotice(`We couldn't find a route called “${routeParam}”. Showing live buses instead.`);
      return;
    }
    if (filter !== target.kind) setFilter(target.kind);
    setRouteNotice(null);
    if (!live) return; // wait for live positions before picking a bus

    appliedParamRef.current = routeParam;
    const candidates = live.trips.filter((t) => t.route_id === target.id);
    const running = candidates.filter((t) => t.status === "running").sort((a, b) => b.progress - a.progress);
    const pick = running[0] ?? candidates[0] ?? null;
    clearPanTimer();
    if (!pick) {
      setOpenTripId(null);
      setSelectedTripId(null);
      setRouteNotice(
        `No live bus on ${target.code} right now — showing other ${
          target.kind === "long_distance" ? "long-distance coaches" : "local buses"
        }.`
      );
    } else {
      // Expand the sheet first, then pan to the preselected bus on the resized map.
      setOpenTripId(pick.trip_id);
      setSelectedTripId(null);
      panTimerRef.current = window.setTimeout(() => {
        panTimerRef.current = null;
        setSelectedTripId(pick.trip_id);
      }, 180);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [routeParam, routesReady, allRoutes, live]);

  /* ---- Clear a selection whose bus is no longer in the live feed ---- */
  useEffect(() => {
    if (!live) return;
    const gone = (id: string | null) => id !== null && !live.trips.some((t) => t.trip_id === id);
    if (gone(openTripId) || gone(selectedTripId)) {
      clearPanTimer();
      setOpenTripId(null);
      setSelectedTripId(null);
    }
  }, [openTripId, selectedTripId, live, clearPanTimer]);

  const changeFilter = (next: MapFilter) => {
    if (next === filter) return;
    clearPanTimer();
    setFilter(next);
    setOpenTripId(null);
    setSelectedTripId(null);
    setRouteNotice(null);
    if (routeParam) {
      const p = new URLSearchParams(params);
      p.delete("route");
      setParams(p, { replace: true });
    }
  };

  /* ---- Derived map data ---- */
  const activeDetails = useMemo<RouteDetail[]>(
    () => Object.values(detailMap ?? {}).filter((r) => r.kind === filter),
    [detailMap, filter]
  );

  const mapRoutes = useMemo<MapRoute[]>(
    () =>
      activeDetails
        .filter((r) => Array.isArray(r.path) && r.path.length >= 2)
        .map((r) => ({ id: r.id, path: r.path, color: r.color })),
    [activeDetails]
  );

  const mapStops = useMemo<MapStop[]>(() => {
    const byId = new Map<string, MapStop>();
    for (const r of activeDetails) {
      for (const s of r.stops ?? []) {
        if (!Number.isFinite(s.lat) || !Number.isFinite(s.lng)) continue;
        const existing = byId.get(s.stop_id);
        const eta = s.eta_minutes;
        if (!existing) {
          byId.set(s.stop_id, {
            stop_id: s.stop_id,
            name: s.name,
            lat: s.lat,
            lng: s.lng,
            eta_minutes: eta,
            color: r.color,
          });
        } else if (typeof eta === "number" && (existing.eta_minutes == null || eta < existing.eta_minutes)) {
          // Shared stops (e.g. Polokwane CBD) show the soonest bus and that route's colour.
          existing.eta_minutes = eta;
          existing.color = r.color;
        }
      }
    }
    return [...byId.values()];
  }, [activeDetails]);

  const trips = useMemo<LiveTrip[]>(() => {
    const list = (live?.trips ?? []).filter((t) => t.route_kind === filter);
    return [...list].sort((a, b) => {
      const ae = a.next_stop?.eta_minutes ?? Infinity;
      const be = b.next_stop?.eta_minutes ?? Infinity;
      if (ae !== be) return ae - be;
      return a.route_code.localeCompare(b.route_code) || a.bus_label.localeCompare(b.bus_label);
    });
  }, [live, filter]);

  const selectedTrip = useMemo<LiveTrip | null>(
    () => (openTripId ? trips.find((t) => t.trip_id === openTripId) ?? null : null),
    [trips, openTripId]
  );
  const selectedRoute = selectedTrip ? allRoutes.find((r) => r.id === selectedTrip.route_id) ?? null : null;
  const canBook = selectedRoute?.booking_enabled === true;
  const otherFilter: MapFilter = filter === "local" ? "long_distance" : "local";
  const otherHasTrips = (live?.trips ?? []).some((t) => t.route_kind === otherFilter);

  /* ---- Selected bus: driver + operator cards + report context ---- */
  const driver = normaliseDriver(selectedTrip?.driver ?? null);
  const driverRating = driver ? ratingText(driver.rating) : null;
  const driverYears = driver ? driverYearsLabel(driver.experience_years) : null;
  const driverLanguages = driver && Array.isArray(driver.languages) ? driver.languages.filter(Boolean) : [];
  const liveOperator = selectedTrip ? ((selectedTrip.operator as Operator | null | undefined) ?? null) : null;
  const operatorInfo: OperatorInfo | null = selectedTrip
    ? liveOperator
      ? {
          id: liveOperator.id,
          name: liveOperator.name,
          tagline: liveOperator.tagline,
          color: liveOperator.color || selectedTrip.route_color || "var(--brand)",
          since: liveOperator.since,
          operating_area: liveOperator.operating_area,
          rating: liveOperator.rating,
        }
      : selectedRoute
      ? {
          id: selectedRoute.operator_id,
          name: selectedRoute.operator_name,
          color: selectedRoute.operator_color || selectedRoute.color || "var(--brand)",
        }
      : null
    : null;
  const operatorRating = ratingText(operatorInfo?.rating);
  const operatorMeta = [operatorInfo?.since ? `Since ${operatorInfo.since}` : null, operatorInfo?.operating_area || null]
    .filter(Boolean)
    .join(" · ");

  const openReport = (trip: LiveTrip) => {
    setReportTrip(trip);
    setReportOpen(true);
  };
  const reportContext = reportTrip
    ? [reportTrip.bus_label, reportTrip.route_code, normaliseDriver(reportTrip.driver)?.name].filter(Boolean).join(" · ")
    : undefined;

  const warn = detailsPoll.error
    ? "Route details paused — showing the last update."
    : livePoll.error
    ? "Live bus positions paused — showing the last update."
    : (mapData?.failed ?? 0) > 0
    ? "Some route lines couldn't load — live buses are still shown."
    : null;

  const retry = () => {
    void detailsPoll.refresh();
    void livePoll.refresh();
  };

  const filterLabel = filter === "local" ? "local buses" : "long-distance coaches";
  const countLabel = filter === "local" ? (trips.length === 1 ? "bus" : "buses") : trips.length === 1 ? "coach" : "coaches";

  return (
    <div className="map-page" style={{ "--route-color": selectedTrip?.route_color ?? "var(--brand)" } as CSSProperties}>
      {/* ---------- Top header ---------- */}
      <header className="map-head">
        <div className="map-head__top">
          <div className="map-head__title">
            <h1 className="map-head__h1">Live buses</h1>
            <span className="map-head__live">
              <LiveDot /> Live
            </span>
          </div>
          <div className="map-head__count" aria-live="polite">
            {liveReady ? (
              <>
                <strong>{trips.length}</strong>
                <span>{countLabel}</span>
              </>
            ) : (
              <span>Loading…</span>
            )}
          </div>
        </div>
        <SegmentedControl
          options={FILTER_OPTIONS}
          value={filter}
          onChange={changeFilter}
          ariaLabel="Filter live buses by route type"
          className="map-head__seg"
        />
        <p className="map-head__demo">
          <Info size={12} aria-hidden="true" /> Demo: bus positions are simulated, not GPS. Updates every 2 seconds.
        </p>
      </header>

      {routeNotice && (
        <div className="map-notice" role="status">
          <Info size={14} aria-hidden="true" />
          <span className="grow">{routeNotice}</span>
        </div>
      )}

      {warn && !fatalError && (
        <div className="map-warn" role="status">
          <TriangleAlert size={14} aria-hidden="true" />
          <span className="grow">{warn}</span>
          <button type="button" className="map-warn__retry" onClick={retry}>
            Retry
          </button>
        </div>
      )}

      {fatalError ? (
        <div className="map-state">
          <div className="map-state__card">
            <ErrorState
              title="We couldn't load the live map"
              message={fatalError.message || "Check your connection and try again."}
              onRetry={retry}
            />
          </div>
        </div>
      ) : initialLoading ? (
        <div className="map-state map-state--loading" role="status">
          <Spinner size={26} />
          <strong>Finding live buses…</strong>
          <span>Loading routes, stops and bus positions.</span>
        </div>
      ) : (
        <>
          {/* ---------- Map ---------- */}
          <div className="map-stage">
            <TransitMap
              routes={mapRoutes}
              stops={mapStops}
              trips={trips}
              selectedTripId={selectedTripId}
              onSelectTrip={selectTrip}
              fit="routes"
              className="map-canvas"
            />
          </div>

          {/* ---------- Bottom sheet ---------- */}
          <section className="map-sheet" aria-label="Live buses list and selected bus">
            <div className="map-sheet__grip" aria-hidden="true" />

            {selectedTrip ? (
              <>
              <div className="map-bus" style={{ "--bus-color": selectedTrip.route_color } as CSSProperties}>
                <div className="map-bus__head">
                  <RouteBadge code={selectedTrip.route_code} color={selectedTrip.route_color} />
                  <div className="map-bus__titles">
                    <div className="map-bus__route">{selectedTrip.route_name}</div>
                    <div className="map-bus__sub">
                      {selectedTrip.operator_name} · {selectedTrip.bus_label} ·{" "}
                      <span className="mono">{selectedTrip.registration}</span>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="map-bus__close"
                    onClick={closeTrip}
                    aria-label="Close bus details"
                  >
                    <X size={17} aria-hidden="true" />
                  </button>
                </div>

                <div className="map-bus__next">
                  <div className="map-bus__next-text">
                    <span className="map-bus__label">Next stop</span>
                    <strong className="map-bus__next-name">
                      {selectedTrip.next_stop
                        ? selectedTrip.next_stop.name
                        : selectedTrip.current_stop
                        ? `At ${selectedTrip.current_stop.name}`
                        : "At destination"}
                    </strong>
                  </div>
                  {selectedTrip.next_stop && (
                    <span className="map-bus__eta">{formatEta(selectedTrip.next_stop.eta_minutes)}</span>
                  )}
                </div>

                <div className="map-bus__meta">
                  <CrowdingPill crowding={selectedTrip.crowding} occupancyPercent={selectedTrip.occupancy_percent} />
                  <span className="map-bus__est">
                    {selectedTrip.onboard}/{selectedTrip.capacity} estimated on board
                  </span>
                  {selectedTrip.status === "suspended" && (
                    <Badge tone="amber" icon={<TriangleAlert size={12} aria-hidden="true" />}>
                      Service paused
                    </Badge>
                  )}
                </div>

                {selectedTrip.status === "suspended" && (
                  <p className="map-bus__hint map-bus__hint--warn">
                    This bus is paused because of a service issue.{" "}
                    <Link to="/alerts">Check service alerts</Link> for updates.
                  </p>
                )}

                <div className="map-bus__actions">
                  <Link to={`/routes/${encodeURIComponent(selectedTrip.route_id)}`} className="btn btn--secondary btn--sm map-bus__btn">
                    View route <ChevronRight size={14} aria-hidden="true" />
                  </Link>
                  {canBook ? (
                    <Link
                      to={`/book/${encodeURIComponent(selectedTrip.route_id)}?trip=${encodeURIComponent(selectedTrip.trip_id)}`}
                      className="btn btn--primary btn--sm map-bus__btn"
                    >
                      <Ticket size={14} aria-hidden="true" /> Buy a pass
                    </Link>
                  ) : (
                    <Link to={`/routes/${encodeURIComponent(selectedTrip.route_id)}`} className="btn btn--ghost btn--sm map-bus__btn">
                      {selectedTrip.route_kind === "long_distance" ? "Booking info" : "Route details"}
                    </Link>
                  )}
                </div>

                <button
                  type="button"
                  className="map-bus__report"
                  onClick={() => openReport(selectedTrip)}
                  aria-haspopup="dialog"
                  title="Reports go to the operator. Your name and number are never shared."
                >
                  <Flag size={14} aria-hidden="true" /> Report a concern
                </button>
              </div>

              {/* ---------- Driver card ---------- */}
              {driver ? (
                <section className="map-driver" aria-label={`Driver: ${driver.name}`}>
                  <div className="map-driver__head">
                    <span className="map-driver__avatar" aria-hidden="true">
                      {initials(driver.name)}
                    </span>
                    <div className="map-driver__id">
                      <div className="map-driver__eyebrow">Your driver</div>
                      <div className="map-driver__name">{driver.name}</div>
                      <div className="map-driver__meta">
                        {driverYears && <span>{driverYears}</span>}
                        {driverYears && driverLanguages.length > 0 && <span aria-hidden="true">·</span>}
                        {driverLanguages.length > 0 && <span>{driverLanguages.join(" · ")}</span>}
                      </div>
                    </div>
                    {driverRating !== null && (
                      <span className="map-rating" title="Demo rating — seeded demo data, not real reviews">
                        <Star size={12} fill="currentColor" aria-hidden="true" /> {driverRating}{" "}
                        <small>Demo rating</small>
                      </span>
                    )}
                  </div>
                  {driver.bio && <p className="map-driver__bio">{driver.bio}</p>}
                  <div className="map-driver__assign">
                    <Bus size={12} aria-hidden="true" /> Assigned to {selectedTrip.bus_label}
                  </div>
                </section>
              ) : (
                <section className="map-driver map-driver--none" aria-label="Driver not assigned">
                  <div className="map-driver__head">
                    <span className="map-driver__avatar map-driver__avatar--none" aria-hidden="true">
                      <UserRound size={18} />
                    </span>
                    <div className="map-driver__id">
                      <div className="map-driver__eyebrow">Your driver</div>
                      <div className="map-driver__name">Driver not assigned</div>
                      <div className="map-driver__meta">
                        <span>The operator hasn't assigned a driver to this bus yet.</span>
                      </div>
                    </div>
                  </div>
                </section>
              )}

              {/* ---------- Operator card ---------- */}
              {operatorInfo && (
                <section
                  className="map-operator"
                  style={{ "--op-color": operatorInfo.color } as CSSProperties}
                  aria-label={`Operator: ${operatorInfo.name}`}
                >
                  <div className="map-operator__head">
                    <span className="map-operator__mark" aria-hidden="true">
                      {initials(operatorInfo.name)}
                    </span>
                    <div className="map-operator__id">
                      <div className="map-operator__eyebrow">Operator</div>
                      <div className="map-operator__name">{operatorInfo.name}</div>
                      {operatorInfo.tagline && <div className="map-operator__tagline">{operatorInfo.tagline}</div>}
                    </div>
                    {operatorRating !== null && (
                      <span className="map-rating map-rating--operator" title="Demo rating — seeded demo data, not real reviews">
                        <Star size={12} fill="currentColor" aria-hidden="true" /> {operatorRating} <small>(demo)</small>
                      </span>
                    )}
                  </div>
                  {operatorMeta && <div className="map-operator__meta">{operatorMeta}</div>}
                  <Link to={`/operators/${encodeURIComponent(operatorInfo.id)}`} className="map-operator__link">
                    View operator profile <ArrowRight size={14} aria-hidden="true" />
                  </Link>
                </section>
              )}
              </>
            ) : (
              <div className="map-sheet__hint">
                <span className="map-sheet__hint-icon" aria-hidden="true">
                  <MapPin size={14} />
                </span>
                <span>
                  <strong>Tap a bus</strong> on the map or in the list to see its next stop, ETA, driver and operator.
                </span>
              </div>
            )}

            {/* ---------- Always-present list equivalent ---------- */}
            <div className="map-list-wrap">
              <div className="map-list__head">
                <h2 className="map-list__title">
                  {selectedTrip ? "All live buses" : filter === "local" ? "Local buses" : "Long-distance coaches"}{" "}
                  {liveReady && <span className="map-list__count">{trips.length}</span>}
                </h2>
                <span className="map-list__meta">
                  <LiveDot /> Live
                </span>
              </div>

              {!liveReady ? (
                livePoll.error ? (
                  <div className="map-live-error" role="alert">
                    <span className="grow">Live bus positions aren't available right now.</span>
                    <button type="button" className="map-warn__retry" onClick={() => void livePoll.refresh()}>
                      Retry
                    </button>
                  </div>
                ) : (
                  <MapListSkeleton />
                )
              ) : trips.length === 0 ? (
                <div className="map-empty">
                  <span className="map-empty__icon" aria-hidden="true">
                    <Bus size={20} />
                  </span>
                  <div className="map-empty__text">
                    <strong>No live {filterLabel} right now</strong>
                    <span>
                      {otherHasTrips
                        ? "Try the other filter to see what's moving."
                        : "Buses appear here as soon as a trip starts. Check the route list for scheduled times."}
                    </span>
                  </div>
                  {otherHasTrips && (
                    <button type="button" className="btn btn--secondary btn--sm" onClick={() => changeFilter(otherFilter)}>
                      Show {otherFilter === "local" ? "local buses" : "long-distance"}
                    </button>
                  )}
                </div>
              ) : (
                <ul className="map-list no-scrollbar" aria-label={`All live ${filterLabel}`}>
                  {trips.map((t) => {
                    const selected = t.trip_id === openTripId;
                    const crowd = crowdingInfo(t.crowding, t.occupancy_percent).label;
                    return (
                      <li key={t.trip_id} className="map-list__item">
                        <button
                          type="button"
                          className={`map-chip ${selected ? "is-selected" : ""}`.trim()}
                          aria-pressed={selected}
                          aria-label={`${t.route_code} ${t.bus_label} on ${t.route_name}. ${tripNextText(t)}. Crowding: ${crowd}. ${
                            t.status === "suspended" ? "Service paused. " : ""
                          }${selected ? "Selected — details shown above." : "Show details."}`}
                          onClick={() => selectTrip(t.trip_id)}
                        >
                          <span className="map-chip__top">
                            <RouteBadge code={t.route_code} color={t.route_color} />
                            <span className="map-chip__bus">{t.bus_label}</span>
                            {t.status === "suspended" && <span className="map-chip__paused">Paused</span>}
                          </span>
                          <span className="map-chip__next">
                            {t.next_stop ? (
                              <>
                                Next: {t.next_stop.name}
                              </>
                            ) : (
                              "At destination"
                            )}
                          </span>
                          <span className="map-chip__foot">
                            <span className="map-chip__eta">
                              {t.next_stop ? formatEta(t.next_stop.eta_minutes) : "—"}
                            </span>
                            <CrowdingPill crowding={t.crowding} occupancyPercent={t.occupancy_percent} />
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            <p className="map-sheet__fine">
              Demo: buses are simulated, not GPS. Crowding is reported by the driver; onboard counts are estimates.
            </p>
          </section>
        </>
      )}

      {/* ---------- Report a concern (shared sheet; trip-derived) ---------- */}
      <ReportSheet
        open={reportOpen}
        onClose={() => setReportOpen(false)}
        tripId={reportTrip?.trip_id ?? null}
        contextLabel={reportContext}
      />
    </div>
  );
}
