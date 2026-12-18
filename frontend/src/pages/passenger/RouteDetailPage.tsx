import { Link, useParams } from "react-router-dom";
import type { CSSProperties, ReactNode } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  Bus,
  BusFront,
  CalendarClock,
  ChevronRight,
  Clock,
  Coins,
  Flag,
  Info,
  Lock,
  MapPin,
  QrCode,
  RouteOff,
  Search,
  Ticket,
  Timer,
  TriangleAlert,
  UserRound,
} from "lucide-react";
import {
  AlertBanner,
  BackButton,
  Badge,
  Button,
  CrowdingPill,
  EmptyState,
  ErrorState,
  LiveDot,
  RouteBadge,
  Skeleton,
} from "../../components/ui";
import TransitMap from "../../components/TransitMap";
import { ApiError, api } from "../../lib/api";
import { formatCredits, formatDuration, formatEta, formatRand, formatTime } from "../../lib/format";
import { useDocumentTitle, usePolling } from "../../lib/hooks";
import type { LiveTrip, RouteDetail, RouteStop } from "../../lib/types";
import "./RouteDetailPage.css";

interface RideStep {
  icon: ReactNode;
  title: string;
  text: string;
}

function runningTrips(trips: LiveTrip[]): LiveTrip[] {
  return trips.filter((t) => t.status === "running");
}

/** The next bus at the origin is the running trip closest to finishing its loop. */
function nearestOriginTrip(trips: LiveTrip[]): LiveTrip | undefined {
  let best: LiveTrip | undefined;
  for (const t of trips) {
    if (t.status !== "running") continue;
    if (!best || t.progress > best.progress) best = t;
  }
  return best;
}

function operatingText(route: RouteDetail): string {
  if (route.operates) return route.operates;
  const parts = [route.days, route.first_bus && route.last_bus ? `${route.first_bus}–${route.last_bus}` : ""].filter(Boolean);
  return parts.join(" · ") || "See the operator for times";
}

function operatingHint(route: RouteDetail): string {
  if (route.first_bus && route.last_bus) return `First bus ${route.first_bus} · Last bus ${route.last_bus}`;
  return route.days || "Scheduled service";
}

function frequencyText(route: RouteDetail): string {
  if (route.headway_text) return route.headway_text;
  return route.frequency_minutes ? `Every ${route.frequency_minutes} min` : "Timed departures";
}

function frequencyHint(route: RouteDetail): string {
  if (route.frequency_minutes) return `A bus about every ${route.frequency_minutes} min`;
  return "Long-distance coaches run to a timetable";
}

/* ------------------------------------------------------------------ */
/* Loading + not-found states                                         */
/* ------------------------------------------------------------------ */
function DetailSkeleton() {
  return (
    <div className="page route-detail" aria-busy="true">
      <div className="route-skel-hero" aria-hidden="true">
        <div className="row between">
          <Skeleton width={42} height={42} radius={99} />
          <Skeleton width={132} height={26} radius={10} />
        </div>
        <Skeleton width="72%" height={30} />
        <Skeleton width="88%" height={16} />
        <Skeleton width="62%" height={14} />
        <Skeleton width="100%" height={16} />
      </div>
      <div className="route-skel-next" aria-hidden="true">
        <div className="row between">
          <Skeleton width={86} height={14} />
          <Skeleton width={128} height={14} />
        </div>
        <Skeleton width="54%" height={42} />
        <Skeleton width="100%" height={68} radius={16} />
      </div>
      <div className="route-skel-card" aria-hidden="true">
        <Skeleton width="100%" height={230} radius={22} />
      </div>
      <div className="route-skel-grid" aria-hidden="true">
        <Skeleton width="100%" height={92} radius={18} />
        <Skeleton width="100%" height={92} radius={18} />
        <Skeleton width="100%" height={92} radius={18} />
        <Skeleton width="100%" height={92} radius={18} />
      </div>
      <span className="sr-only" role="status">
        Loading route details…
      </span>
    </div>
  );
}

function NotFound({ routeId }: { routeId: string }) {
  const shown = routeId.length > 28 ? `${routeId.slice(0, 28)}…` : routeId;
  return (
    <div className="page route-detail route-detail--missing">
      <div className="route-missing__head">
        <BackButton to="/routes" label="Back to all routes" />
      </div>
      <div className="route-missing__card">
        <EmptyState
          icon={<RouteOff size={26} />}
          title="We can't find that route"
          description={
            shown
              ? `There's no route called “${shown}” on TransitHub right now. It may have been renamed or removed — the routes below are still running.`
              : "That route isn't on TransitHub right now. It may have been renamed or removed."
          }
          action={
            <div className="route-missing__actions">
              <Link to="/routes" className="btn btn--primary">
                <Search size={16} aria-hidden="true" /> Browse all routes
              </Link>
              <Link to="/" className="btn btn--secondary">
                Back to home
              </Link>
            </div>
          }
        />
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Next-bus live card                                                 */
/* ------------------------------------------------------------------ */
function NextBusCard({ route }: { route: RouteDetail }) {
  const live = runningTrips(route.live_trips ?? []);
  const suspended = (route.live_trips ?? []).filter((t) => t.status === "suspended").length;
  const nearest = nearestOriginTrip(live);
  const next = route.next_departure_minutes;
  const crowding = route.crowding ?? nearest?.crowding ?? null;
  const occupancy = nearest?.occupancy_percent ?? undefined;

  return (
    <section className="route-next" aria-labelledby="route-next-title">
      <div className="route-next__top">
        <span className="route-next__live">
          <LiveDot onDark /> Live now
        </span>
        <span className="route-next__demo">Demo · buses are simulated</span>
      </div>

      <div className="route-next__body">
        <div className="route-next__main">
          <h2 id="route-next-title" className="route-next__label">
            Next bus from {route.origin}
          </h2>
          {next === null ? (
            <>
              <div className="route-next__eta route-next__eta--none">No live bus</div>
              <p className="route-next__sub">Nothing is running on this route right now. Check the schedule below and try again soon.</p>
            </>
          ) : (
            <>
              <div className="route-next__eta">{formatEta(next)}</div>
              <p className="route-next__sub">
                {next <= 0 ? "Leaving now" : "Until the next bus leaves"} towards {route.destination}
              </p>
            </>
          )}
        </div>

        <div className="route-next__side">
          <div className="route-next__stat">
            <span className="route-next__label">Live buses</span>
            <span className="route-next__stat-val">
              <Bus size={15} aria-hidden="true" /> {live.length} {live.length === 1 ? "bus" : "buses"} running
            </span>
          </div>
          <div className="route-next__stat">
            <span className="route-next__label">On the next bus</span>
            {crowding ? (
              <CrowdingPill crowding={crowding} occupancyPercent={occupancy} />
            ) : (
              <span className="route-next__none">No live bus to check</span>
            )}
          </div>
        </div>
      </div>

      {suspended > 0 && (
        <p className="route-next__paused">
          <TriangleAlert size={13} aria-hidden="true" /> {suspended} {suspended === 1 ? "bus is" : "buses are"} paused — see the
          service alert above.
        </p>
      )}

      <p className="route-next__fine">
        Next-bus time comes from the demo simulation clock. Crowding is reported by the driver; passenger numbers are estimates,
        not sensor readings.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Map preview                                                        */
/* ------------------------------------------------------------------ */
function MapPreview({ route }: { route: RouteDetail }) {
  const stops = route.stops ?? [];
  const mapStops = stops.map((s) => ({
    stop_id: s.stop_id,
    name: s.name,
    lat: s.lat,
    lng: s.lng,
    eta_minutes: s.eta_minutes,
    order: s.order,
    color: route.color,
  }));
  const path = Array.isArray(route.path) ? route.path : [];
  const trips = route.live_trips ?? [];
  const mapUrl = `/map?route=${encodeURIComponent(route.id)}`;

  return (
    <section className="route-map" aria-labelledby="route-map-title">
      <div className="section-head">
        <h2 id="route-map-title" className="section-title">
          Route map
        </h2>
        <Link to={mapUrl} className="section-link">
          Open live map <ArrowUpRight size={14} aria-hidden="true" />
        </Link>
      </div>
      <div className="route-map__wrap">
        <TransitMap
          routes={[{ id: route.id, path, color: route.color }]}
          stops={mapStops}
          trips={trips}
          selectedRouteId={route.id}
          fit="selected"
          interactive={false}
          className="route-map__canvas"
          compact
        />
      </div>
      <p className="route-map__note">
        <MapPin size={12} aria-hidden="true" /> {stops.length} stops · live bus markers are a demo simulation
      </p>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Facts grid                                                         */
/* ------------------------------------------------------------------ */
function Fact({
  icon,
  label,
  value,
  hint,
  action,
  wide = false,
}: {
  icon: ReactNode;
  label: string;
  value: string;
  hint?: string;
  action?: ReactNode;
  wide?: boolean;
}) {
  return (
    <div className={`route-fact ${wide ? "route-fact--wide" : ""}`.trim()}>
      <span className="route-fact__icon" aria-hidden="true">
        {icon}
      </span>
      <div className="route-fact__body">
        <div className="route-fact__label">{label}</div>
        <div className="route-fact__value">{value}</div>
        {hint && <div className="route-fact__hint">{hint}</div>}
        {action}
      </div>
    </div>
  );
}

function FactsGrid({ route }: { route: RouteDetail }) {
  const isLong = route.kind === "long_distance";
  return (
    <section className="route-facts" aria-labelledby="route-facts-title">
      <h2 id="route-facts-title" className="section-title route-facts__title">
        Route facts
      </h2>
      <div className="route-facts__grid">
        <Fact
          icon={<Coins size={17} />}
          label="Fare"
          value={formatCredits(route.fare_credits)}
          hint={`${formatRand(route.fare_credits)} · 1 credit = R1`}
        />
        <Fact
          icon={<Clock size={17} />}
          label="Frequency"
          value={frequencyText(route)}
          hint={frequencyHint(route)}
        />
        <Fact
          icon={<Timer size={17} />}
          label="Journey time"
          value={`≈ ${formatDuration(route.duration_minutes)}`}
          hint="Scheduled, not live"
        />
        <Fact
          icon={<UserRound size={17} />}
          label="Operator"
          value={route.operator_name || "—"}
          hint={isLong ? "Long-distance coach operator" : "Local city-bus operator"}
          action={
            route.operator_id ? (
              <Link
                to={`/operators/${encodeURIComponent(route.operator_id)}`}
                className="route-fact__link"
                aria-label={`View ${route.operator_name || "operator"} profile`}
              >
                View profile <ArrowRight size={12} aria-hidden="true" />
              </Link>
            ) : undefined
          }
        />
        <Fact
          icon={<CalendarClock size={17} />}
          label="Operating hours"
          value={operatingText(route)}
          hint={operatingHint(route)}
          wide
        />
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Stop timeline                                                      */
/* ------------------------------------------------------------------ */
function StopTimeline({ route, stops }: { route: RouteDetail; stops: RouteStop[] }) {
  if (stops.length === 0) {
    return (
      <section className="route-stops" aria-labelledby="route-stops-title">
        <h2 id="route-stops-title" className="section-title route-stops__title">
          Stops & times
        </h2>
        <div className="notice">
          <Info size={15} aria-hidden="true" />
          <span>Stop details for this route aren't available yet. Check back shortly.</span>
        </div>
      </section>
    );
  }
  return (
    <section className="route-stops" aria-labelledby="route-stops-title">
      <div className="section-head route-stops__head">
        <h2 id="route-stops-title" className="section-title route-stops__title">
          Stops &amp; times
        </h2>
        <span className="route-stops__legend">
          <LiveDot /> Next bus ETA
        </span>
      </div>
      <div className="route-stops__card">
        <ol className="route-stops__list" aria-label={`Stops on ${route.code}, from ${route.origin} to ${route.destination}`}>
          {stops.map((s, i) => {
            const first = i === 0;
            const last = i === stops.length - 1;
            const eta = s.eta_minutes;
            const hasEta = eta !== null && eta !== undefined && Number.isFinite(eta);
            const due = hasEta && eta <= 0;
            return (
              <li
                key={`${s.stop_id}-${i}`}
                className={`route-stop ${first ? "is-first" : ""} ${last ? "is-last" : ""}`.trim()}
              >
                <span className="route-stop__rail" aria-hidden="true">
                  <span className="route-stop__dot">{first ? <Bus size={11} /> : last ? <Flag size={11} /> : null}</span>
                </span>
                <div className="route-stop__body">
                  <div className="route-stop__main">
                    <div className="route-stop__name-row">
                      <span className="route-stop__name">
                        <span className="sr-only">
                          Stop {i + 1} of {stops.length}:{" "}
                        </span>
                        {s.name}
                      </span>
                      {first && <Badge tone="green">Start</Badge>}
                      {last && <Badge tone="neutral">End</Badge>}
                    </div>
                    <div className="route-stop__meta">
                      {s.area && <span>{s.area}</span>}
                      {s.area && <span aria-hidden="true">·</span>}
                      <span className="mono">+{Math.max(0, Math.round(s.minutes_from_origin ?? 0))} min</span>
                      {first && <span>from start</span>}
                    </div>
                  </div>
                  <div className="route-stop__eta">
                    <span className="route-stop__eta-label">Next bus</span>
                    <span
                      className={`route-stop__eta-val ${due ? "is-now" : ""} ${hasEta ? "" : "route-stop__eta-val--none"}`.trim()}
                    >
                      {hasEta ? formatEta(eta) : "—"}
                    </span>
                  </div>
                </div>
              </li>
            );
          })}
        </ol>
      </div>
      <p className="route-stops__note">
        Next-bus times come from the demo simulation and update every few seconds. “+” times are the scheduled minutes from{" "}
        {route.origin}.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* How to ride                                                        */
/* ------------------------------------------------------------------ */
function HowToRide({ route }: { route: RouteDetail }) {
  const isLong = route.kind === "long_distance";
  const steps: RideStep[] = isLong
    ? [
        {
          icon: <MapPin size={16} />,
          title: "Get to the station",
          text: `The coach leaves from ${route.origin}. Arrive about 20 minutes before departure.`,
        },
        {
          icon: <Ticket size={16} />,
          title: "Buy at the counter",
          text: `Seat reservations aren't in the app yet — get your ticket at the ${route.operator_name} counter.`,
        },
        {
          icon: <BusFront size={16} />,
          title: "Find your bay",
          text: "Ask the counter staff which bay your coach leaves from, and check the destination on the coach.",
        },
        {
          icon: <Flag size={16} />,
          title: "Settle in & enjoy",
          text: "Keep your ticket handy. Tell the driver your stop if you're not sure when to get off.",
        },
      ]
    : [
        {
          icon: <Search size={16} />,
          title: "Find your stop",
          text: `Use the map and stop list above to see where to wait for ${route.code}.`,
        },
        {
          icon: <Ticket size={16} />,
          title: "Buy your pass",
          text: "Pay with credits and your PIN in the app — or cash where the operator accepts it.",
        },
        {
          icon: <Bus size={16} />,
          title: "Check the route code",
          text: `Look for ${route.code} on the front of the bus and ask: “Does this bus go to ${route.destination}?”`,
        },
        {
          icon: <QrCode size={16} />,
          title: "Show your code & get off",
          text: "Show your boarding code to the driver, then tell them where you're getting off.",
        },
      ];

  return (
    <section className="route-how" aria-labelledby="route-how-title">
      <div className="section-head">
        <h2 id="route-how-title" className="section-title">
          How to ride this route
        </h2>
        <Link to="/guide" className="section-link">
          Full guide <ChevronRight size={14} aria-hidden="true" />
        </Link>
      </div>
      <div className="route-how__grid">
        {steps.map((step, i) => (
          <div key={step.title} className="route-how__step">
            <div className="route-how__top">
              <span className="route-how__num" aria-hidden="true">
                {i + 1}
              </span>
              <span className="route-how__icon" aria-hidden="true">
                {step.icon}
              </span>
            </div>
            <div className="route-how__step-title">
              <span className="sr-only">Step {i + 1}: </span>
              {step.title}
            </div>
            <p className="route-how__step-text">{step.text}</p>
          </div>
        ))}
      </div>
      <p className="route-how__note">
        First time on a bus? The <Link to="/guide">bus guide</Link> walks you through it, from finding your stop to getting off.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Long-distance booking info                                         */
/* ------------------------------------------------------------------ */
function BookingInfo({ route }: { route: RouteDetail }) {
  const note =
    route.booking_note || "Seat reservations open in Phase 2 — buy at the counter for now.";
  return (
    <section className="route-booking" aria-labelledby="route-booking-title">
      <div className="route-booking__head">
        <span className="route-booking__icon" aria-hidden="true">
          <Info size={17} />
        </span>
        <h2 id="route-booking-title" className="route-booking__title">
          How to book this coach
        </h2>
      </div>
      <div className="notice notice--amber route-booking__notebox">
        <TriangleAlert size={15} aria-hidden="true" />
        <span>
          <strong>Not bookable in the app yet.</strong> {note}
        </span>
      </div>
      <ol className="route-booking__steps">
        <li>
          <span className="route-booking__stepnum" aria-hidden="true">
            1
          </span>
          <div>
            <strong>Go to the ticket counter</strong>
            <p>
              Buy your ticket at the {route.operator_name} counter at {route.origin} (or your nearest ticket office).
            </p>
          </div>
        </li>
        <li>
          <span className="route-booking__stepnum" aria-hidden="true">
            2
          </span>
          <div>
            <strong>Ask about today's departures</strong>
            <p>
              {route.operates || route.headway_text || "Coaches run to a daily timetable."} Arrive about 20 minutes before
              departure.
            </p>
          </div>
        </li>
        <li>
          <span className="route-booking__stepnum" aria-hidden="true">
            3
          </span>
          <div>
            <strong>Keep your ticket handy</strong>
            <p>Seat reservations come to the app in Phase 2. Until then, the counter is the way to book.</p>
          </div>
        </li>
      </ol>
      <p className="route-booking__fine">
        You can still use this page for the live map, stops and service alerts. Fares shown ({formatCredits(route.fare_credits)}{" "}
        {formatRand(route.fare_credits)}) are the published coach fares.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Sticky bottom CTA                                                  */
/* ------------------------------------------------------------------ */
function StickyCta({ route }: { route: RouteDetail }) {
  const isLong = route.kind === "long_distance";
  if (isLong) {
    return (
      <div className="route-cta" role="region" aria-label="Long-distance booking">
        <div className="route-cta__inner">
          <Button variant="secondary" size="lg" full disabled icon={<Lock size={16} aria-hidden="true" />}>
            Seat reservations coming soon
          </Button>
          <p className="route-cta__fine">
            Long-distance seats can't be booked in the app yet. Buy at the counter for now — see “How to book this coach” on this
            page.
          </p>
        </div>
      </div>
    );
  }
  return (
    <div className="route-cta" role="region" aria-label="Buy a pass">
      <div className="route-cta__inner">
        <Link to={`/book/${encodeURIComponent(route.id)}`} className="btn btn--primary btn--lg btn--full route-cta__buy">
          <Ticket size={17} aria-hidden="true" /> Buy a pass · {formatCredits(route.fare_credits)}
          <ArrowRight size={16} aria-hidden="true" />
        </Link>
        <p className="route-cta__fine">Boarding pass only — not a reserved seat. You can stand if the bus is full.</p>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                               */
/* ------------------------------------------------------------------ */
function RouteDetailView({ routeId }: { routeId: string }) {
  const poll = usePolling<RouteDetail>(() => api.getRoute(routeId), 2500, !!routeId);
  const route = poll.data;
  const error = poll.error;
  const notFound = !routeId || (error instanceof ApiError && (error.status === 404 || error.code === "ROUTE_NOT_FOUND"));

  useDocumentTitle(notFound ? "Route not found" : route ? `${route.code} ${route.name}` : "Route");

  if (notFound) return <NotFound routeId={routeId} />;

  if (!route && error) {
    return (
      <div className="page route-detail route-detail--missing">
        <div className="route-missing__head">
          <BackButton fallback="/routes" label="Go back" />
        </div>
        <div className="route-missing__card">
          <ErrorState
            title="We couldn't load this route"
            message={error.message || "Check your connection and try again."}
            onRetry={() => void poll.refresh()}
          />
        </div>
      </div>
    );
  }

  if (!route) return <DetailSkeleton />;

  const stops = route.stops ?? [];
  const alerts = [...(route.alerts ?? [])].sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
  const isLong = route.kind === "long_distance";

  return (
    <div className="page route-detail" style={{ "--route-color": route.color } as CSSProperties}>
      {/* ---------- Hero ---------- */}
      <header className="route-hero">
        <div className="route-hero__bar">
          <BackButton fallback="/routes" label="Go back" />
          <div className="route-hero__brand">
            <RouteBadge code={route.code} color={route.color} />
            {route.operator_id ? (
              <Link
                to={`/operators/${encodeURIComponent(route.operator_id)}`}
                className="route-hero__op route-hero__op--link"
                aria-label={`${route.operator_name} — view operator profile`}
              >
                {route.operator_name}
              </Link>
            ) : (
              <span className="route-hero__op">{route.operator_name}</span>
            )}
          </div>
          <Badge tone={isLong ? "violet" : "green"} icon={isLong ? <BusFront size={12} aria-hidden="true" /> : <Bus size={12} aria-hidden="true" />}>
            {isLong ? "Long-distance coach" : "Local bus"}
          </Badge>
        </div>
        <h1 className="route-hero__name">{route.name}</h1>
        <div className="route-hero__od">
          <span className="route-hero__place">
            <MapPin size={13} aria-hidden="true" /> {route.origin}
          </span>
          <ArrowRight size={15} aria-hidden="true" className="route-hero__arrow" />
          <span className="route-hero__place">
            <MapPin size={13} aria-hidden="true" /> {route.destination}
          </span>
        </div>
        {route.description && <p className="route-hero__desc">{route.description}</p>}
        {alerts.length > 0 && (
          <div className="route-hero__alertpill">
            <TriangleAlert size={13} aria-hidden="true" /> {alerts.length} active service {alerts.length === 1 ? "alert" : "alerts"} ·
            see below
          </div>
        )}
      </header>

      {poll.error && (
        <div className="route-warn" role="status">
          <Info size={14} aria-hidden="true" />
          <span className="grow">Live updates paused — showing the last update from {formatTime(new Date(poll.lastUpdated ?? Date.now()).toISOString())}.</span>
          <button type="button" className="route-warn__retry" onClick={() => void poll.refresh()}>
            Retry
          </button>
        </div>
      )}

      {/* ---------- Alerts ---------- */}
      {alerts.length > 0 && (
        <section className="route-alerts" aria-labelledby="route-alerts-title">
          <div className="route-alerts__head">
            <span className="route-alerts__icon" aria-hidden="true">
              <TriangleAlert size={15} />
            </span>
            <h2 id="route-alerts-title" className="route-alerts__title">
              Service alerts for this route
            </h2>
            <span className="route-alerts__count">{alerts.length}</span>
          </div>
          <div className="stack-sm">
            {alerts.map((a) => (
              <AlertBanner key={a.id} alert={a} />
            ))}
          </div>
        </section>
      )}

      {/* ---------- Next bus ---------- */}
      <NextBusCard route={route} />

      {/* ---------- Booking (long-distance) ---------- */}
      {isLong && <BookingInfo route={route} />}

      {/* ---------- Map preview ---------- */}
      <MapPreview route={route} />

      {/* ---------- Facts ---------- */}
      <FactsGrid route={route} />

      {/* ---------- Stops ---------- */}
      <StopTimeline route={route} stops={stops} />

      {/* ---------- How to ride ---------- */}
      <HowToRide route={route} />

      <p className="route-foot">
        Limpopo pilot v0.2 · Demo: bus positions and ETAs are simulated · Fares are demo credits (1 credit = R1) · Fictional
        operators
      </p>

      {/* ---------- Sticky CTA ---------- */}
      <StickyCta route={route} />
    </div>
  );
}

export default function RouteDetailPage() {
  const { routeId } = useParams<{ routeId: string }>();
  return <RouteDetailView key={routeId ?? "missing"} routeId={routeId ?? ""} />;
}
