import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Bus, FlaskConical, Info, RefreshCw, RotateCcw } from "lucide-react";
import { Button, EmptyState, ErrorState, Skeleton } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import { useDocumentTitle, usePolling } from "../../lib/hooks";
import type { DriverTrip, TripStatus } from "../../lib/types";
import TripCard from "./TripCard";
import { ConfirmSheet, driverErrorText, LiveUpdated, PausedBanner } from "./driverUi";
import { firstName, useDriverSession } from "./driverSession";

type TripsResponse = { trips: DriverTrip[] };

const GROUPS: { status: TripStatus; label: string; hint: string | null }[] = [
  { status: "running", label: "Running now", hint: null },
  { status: "suspended", label: "Suspended", hint: "Paused on the map — open to resume or end." },
  { status: "scheduled", label: "Scheduled", hint: "Not on the road yet." },
  { status: "completed", label: "Completed", hint: "Open a run or start a new one." },
];

function HomeSkeleton() {
  return (
    <div className="driver-skel" aria-busy="true" aria-label="Loading today's trips">
      <div className="dh-stats">
        {[0, 1, 2].map((i) => (
          <div key={i} className="dh-stat">
            <Skeleton width="50%" height={26} />
            <Skeleton width="85%" height={10} />
            <Skeleton width="55%" height={9} />
          </div>
        ))}
      </div>
      {[0, 1, 2].map((i) => (
        <div key={i} className="driver-skel__card">
          <div className="row between">
            <Skeleton width="58%" height={18} />
            <Skeleton width={76} height={22} radius={999} />
          </div>
          <Skeleton width="72%" height={12} />
          <Skeleton width="100%" height={8} radius={999} />
          <div className="row between">
            <Skeleton width="36%" height={12} />
            <Skeleton width="32%" height={12} />
          </div>
          <Skeleton width="100%" height={50} radius={999} />
        </div>
      ))}
    </div>
  );
}

export default function DriverHomePage() {
  useDocumentTitle("Driver console");
  const navigate = useNavigate();
  const { driver, operator, authLost } = useDriverSession();
  const poll = usePolling<TripsResponse>(() => api.getDriverTrips(), 2500);
  const { data, error, loading, lastUpdated, refresh } = poll;

  const [manualRefreshing, setManualRefreshing] = useState(false);
  const [busyTripId, setBusyTripId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<{ tripId: string; message: string } | null>(null);
  const [confirmTrip, setConfirmTrip] = useState<DriverTrip | null>(null);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const aliveRef = useRef(true);
  useEffect(() => {
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
    };
  }, []);

  // Session expired / revoked (e.g. operator suspended or driver deactivated) → back to sign-in.
  useEffect(() => {
    if (error && isAuthError(error)) {
      authLost("Your session ended. Please sign in again.");
    }
  }, [error, authLost]);

  const trips = useMemo(() => data?.trips ?? [], [data]);
  const hasData = data !== null;

  const stats = useMemo(() => {
    const active = trips.filter((t) => t.status === "running" || t.status === "suspended");
    return {
      running: trips.filter((t) => t.status === "running").length,
      onBoard: active.reduce((sum, t) => sum + (Number.isFinite(t.onboard) ? Math.max(0, t.onboard) : 0), 0),
      expected: trips.reduce(
        (sum, t) => sum + (Number.isFinite(t.expected_passengers) ? Math.max(0, t.expected_passengers) : 0),
        0
      ),
    };
  }, [trips]);

  const todayLabel = useMemo(
    () =>
      new Intl.DateTimeFormat("en-ZA", {
        weekday: "short",
        day: "numeric",
        month: "short",
        timeZone: "Africa/Johannesburg",
      }).format(new Date()),
    []
  );

  const manualRefresh = useCallback(async () => {
    setManualRefreshing(true);
    try {
      await refresh();
    } finally {
      setManualRefreshing(false);
    }
  }, [refresh]);

  const runStart = useCallback(
    async (trip: DriverTrip, inSheet: boolean) => {
      setBusyTripId(trip.trip_id);
      setActionError(null);
      if (inSheet) {
        setStarting(true);
        setStartError(null);
      }
      try {
        await api.startTrip(trip.trip_id);
        await refresh();
        if (!aliveRef.current) return;
        setConfirmTrip(null);
        setStartError(null);
        navigate(`/driver/trip/${encodeURIComponent(trip.trip_id)}`);
      } catch (err) {
        if (!aliveRef.current) return;
        if (err instanceof ApiError && err.code === "ALREADY_RUNNING") {
          // Someone (or a previous tap) already started this run — the console is the right place to be.
          setConfirmTrip(null);
          setStartError(null);
          navigate(`/driver/trip/${encodeURIComponent(trip.trip_id)}`);
          return;
        }
        const message = driverErrorText(err);
        if (inSheet) setStartError(message);
        else setActionError({ tripId: trip.trip_id, message });
        void refresh();
      } finally {
        if (aliveRef.current) {
          setBusyTripId(null);
          setStarting(false);
        }
      }
    },
    [navigate, refresh]
  );

  const handleStart = (trip: DriverTrip) => {
    setStartError(null);
    void runStart(trip, false);
  };

  const handleStartNew = (trip: DriverTrip) => {
    setActionError(null);
    setStartError(null);
    setConfirmTrip(trip);
  };

  const confirmNewRun = () => {
    if (!confirmTrip || starting) return;
    void runStart(confirmTrip, true);
  };

  const paused = Boolean(error && hasData);

  return (
    <div className="page driver-page driver-home">
      <header className="dh-hero">
        <div className="dh-hero__top">
          <span className="dh-kicker">
            <span className="dh-kicker__dot" aria-hidden="true" />
            Today&apos;s shift · {todayLabel}
          </span>
          <span className="dh-toplink dh-toplink--who">{operator.short_name || operator.name}</span>
        </div>
        <h1 className="dh-title">Molo, {firstName(driver.name)}</h1>
        <p className="dh-lead">
          Here&apos;s your run for today — who&apos;s expected on board, how full your bus is, and anything that needs
          your attention.
        </p>
        <p className="dh-demo">
          <FlaskConical size={13} aria-hidden="true" />
          Demo simulation · {operator.name} · Simulated buses
        </p>
      </header>

      {!hasData && loading && <HomeSkeleton />}

      {!hasData && !loading && error && (
        <div className="driver-state-card">
          <ErrorState
            title="Can't load today's trips"
            message={error.message || "We couldn't reach the driver service. Check the connection and try again."}
            onRetry={() => void manualRefresh()}
          />
        </div>
      )}

      {hasData && (
        <>
          <div className="dh-stats" aria-label="Today's shift at a glance">
            <div className="dh-stat dh-stat--live">
              <span className="dh-stat__value">{stats.running}</span>
              <span className="dh-stat__label">Running now</span>
              <span className="dh-stat__hint">of {trips.length} trips</span>
            </div>
            <div className="dh-stat dh-stat--load">
              <span className="dh-stat__value">{stats.onBoard}</span>
              <span className="dh-stat__label">Est. on board</span>
              <span className="dh-stat__hint">across active buses</span>
            </div>
            <div className="dh-stat dh-stat--expected">
              <span className="dh-stat__value">{stats.expected}</span>
              <span className="dh-stat__label">Expected to board</span>
              <span className="dh-stat__hint">app passengers</span>
            </div>
          </div>

          <section className="dh-trips" aria-labelledby="dh-trips-title">
            <div className="dh-sec-head">
              <div>
                <h2 id="dh-trips-title" className="dh-sec-title">
                  Today&apos;s trips
                </h2>
                <LiveUpdated lastUpdated={lastUpdated} paused={paused} />
              </div>
              <button
                type="button"
                className="driver-icon-btn"
                onClick={() => void manualRefresh()}
                disabled={manualRefreshing}
                aria-label="Refresh trips"
                title="Refresh trips"
              >
                <RefreshCw size={18} aria-hidden="true" className={manualRefreshing ? "driver-spin" : ""} />
              </button>
            </div>

            {paused && <PausedBanner lastUpdated={lastUpdated} onRetry={refresh} />}

            {trips.length === 0 ? (
              <div className="driver-state-card">
                <EmptyState
                  icon={<Bus size={24} aria-hidden="true" />}
                  title="No trips assigned to you yet"
                  description="Ask your operator to assign you to a bus from their Drivers view — your trip will then appear here."
                  action={
                    <Button variant="secondary" icon={<RefreshCw size={14} aria-hidden="true" />} onClick={() => void manualRefresh()}>
                      Refresh
                    </Button>
                  }
                />
              </div>
            ) : (
              GROUPS.map((group) => {
                const items = trips.filter((t) => t.status === group.status);
                if (items.length === 0) return null;
                return (
                  <section key={group.status} className={`dh-group dh-group--${group.status}`} aria-label={group.label}>
                    <div className="dh-group__head">
                      <h3 className="dh-group__title">{group.label}</h3>
                      <span className="dh-group__count">{items.length}</span>
                      {group.hint && <span className="dh-group__hint">{group.hint}</span>}
                    </div>
                    <div className="dh-group__list">
                      {items.map((trip) => (
                        <TripCard
                          key={trip.trip_id}
                          trip={trip}
                          starting={busyTripId === trip.trip_id}
                          actionError={actionError?.tripId === trip.trip_id ? actionError.message : null}
                          onStart={handleStart}
                          onStartNew={handleStartNew}
                        />
                      ))}
                    </div>
                  </section>
                );
              })
            )}
          </section>

          <footer className="dh-footer">
            <p className="dh-footnote">
              <Info size={13} aria-hidden="true" />
              <span>
                On-board figures are estimates: boarded app passengers + walk-ups counted by drivers − walk-ups
                alighted. Crowding is staff-reported, not a sensor.
              </span>
            </p>
            <p className="dh-pilot">TransitHub · Limpopo pilot v0.2 · Simulated buses · Fictional operators</p>
          </footer>
        </>
      )}

      <ConfirmSheet
        open={confirmTrip !== null}
        title="Start a new run?"
        confirmLabel="Start new run"
        confirmIcon={<RotateCcw size={15} aria-hidden="true" />}
        variant="primary"
        cancelLabel="Not now"
        loading={starting}
        error={startError}
        onConfirm={confirmNewRun}
        onClose={() => {
          if (starting) return;
          setConfirmTrip(null);
          setStartError(null);
        }}
      >
        <p>
          Starting a new run for <strong>{confirmTrip?.bus_label ?? "this bus"}</strong> puts it back at the start of
          the route, resets walk-ups to 0 and sets crowding back to &ldquo;Seats available&rdquo;.
        </p>
        <p>
          Any app passengers still holding an active or on-board pass from the last run will be expired or completed.
          Only start a new run when you&apos;re ready to head out.
        </p>
        {confirmTrip && (
          <p className="driver-sheet__muted">
            {confirmTrip.route_code} · {confirmTrip.route_name} · {confirmTrip.registration}
          </p>
        )}
      </ConfirmSheet>
    </div>
  );
}
