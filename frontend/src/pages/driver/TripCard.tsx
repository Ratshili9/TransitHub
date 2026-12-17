import type { CSSProperties, ReactNode } from "react";
import { Link } from "react-router-dom";
import { Bus, ChevronRight, CircleCheck, MapPin, Play, RotateCcw, UserRound } from "lucide-react";
import { Button, CrowdingPill, RouteBadge } from "../../components/ui";
import { formatEta } from "../../lib/format";
import type { DriverTrip } from "../../lib/types";
import {
  crowdingBarColor,
  InlineError,
  safeCount,
  clampPercent,
  TripStatusBadge,
} from "./driverUi";

/** One-line "where is this bus / what does it need" summary that always includes words, not just colour. */
function movementLine(trip: DriverTrip): ReactNode {
  if (trip.status === "running") {
    if (trip.next_stop) {
      return (
        <>
          Next stop <strong>{trip.next_stop.name}</strong> · {formatEta(trip.next_stop.eta_minutes)}
        </>
      );
    }
    return trip.current_stop ? (
      <>
        At the final stop · <strong>{trip.current_stop.name}</strong>
      </>
    ) : (
      "On the route"
    );
  }
  if (trip.status === "suspended") {
    return trip.next_stop ? (
      <>
        Paused before <strong>{trip.next_stop.name}</strong> — resume in the console
      </>
    ) : (
      "Paused on the route — resume in the console"
    );
  }
  if (trip.status === "scheduled") return "Not started yet — start the run when you're ready";
  return "Run ended — open the console to start a new run";
}

export default function TripCard({
  trip,
  starting,
  actionError,
  onStart,
  onStartNew,
}: {
  trip: DriverTrip;
  starting: boolean;
  actionError: string | null;
  onStart: (trip: DriverTrip) => void;
  onStartNew: (trip: DriverTrip) => void;
}) {
  const routeColor = trip.route_color || "#33b48a";
  const onboard = safeCount(trip.onboard);
  const capacity = safeCount(trip.capacity);
  const pct = clampPercent(trip.occupancy_percent);
  const expectedPax = safeCount(trip.expected_passengers);
  const expectedPasses = safeCount(trip.expected_boardings);
  const boardedPax = safeCount(trip.boarded_passengers);
  const titleId = `trip-${trip.trip_id}-title`;
  const canStart = trip.status === "scheduled" || trip.status === "completed";
  const isPaused = trip.status === "suspended";

  return (
    <article
      className={`trip-card trip-card--${trip.status}`}
      style={{ "--route-color": routeColor } as CSSProperties}
      aria-labelledby={titleId}
    >
      <header className="trip-card__head">
        <RouteBadge code={trip.route_code || "—"} color={routeColor} />
        <div className="grow">
          <h4 id={titleId} className="trip-card__route">
            {trip.route_name}
          </h4>
          <p className="trip-card__operator">{trip.operator_name}</p>
        </div>
        <TripStatusBadge status={trip.status} />
      </header>

      <div className="trip-card__bus">
        <span className="trip-card__busline">
          <Bus size={15} aria-hidden="true" />
          <strong>{trip.bus_label}</strong>
          <span className="mono trip-card__reg">{trip.registration}</span>
        </span>
        <span className="trip-card__driver">
          <UserRound size={14} aria-hidden="true" />
          {trip.driver_name}
        </span>
      </div>

      <div className="trip-card__load">
        <div className="trip-load__top">
          <span className="trip-load__count">
            <strong>{onboard}</strong> on board <span className="trip-load__cap">· capacity {capacity}</span>
          </span>
          {trip.status === "completed" ? (
            <span className="trip-ended-tag">
              <CircleCheck size={13} aria-hidden="true" /> Run ended
            </span>
          ) : (
            <CrowdingPill crowding={trip.crowding} occupancyPercent={pct} />
          )}
        </div>
        <div
          className="occ-bar"
          role="img"
          aria-label={`Estimated load ${pct}% — ${onboard} on board, capacity ${capacity}`}
        >
          <span
            className="occ-bar__fill"
            style={{ width: `${pct}%`, background: crowdingBarColor(trip.crowding, pct) }}
          />
        </div>
        <div className="trip-load__meta">
          <span>{pct}% estimated load</span>
          <span className={`trip-move ${isPaused ? "trip-move--paused" : ""} ${trip.status === "completed" ? "trip-move--muted" : ""}`}>
            <MapPin size={13} aria-hidden="true" />
            <span>{movementLine(trip)}</span>
          </span>
        </div>
      </div>

      <div className="trip-card__counts">
        <div className="trip-count trip-count--expected">
          <span className="trip-count__label">Expected to board</span>
          <span className="trip-count__value">{expectedPax}</span>
          <span className="trip-count__hint">
            {expectedPasses === 0
              ? "no app passes waiting"
              : `${expectedPasses} ${expectedPasses === 1 ? "pass" : "passes"} waiting`}
          </span>
        </div>
        <div className="trip-count trip-count--boarded">
          <span className="trip-count__label">Boarded</span>
          <span className="trip-count__value">{boardedPax}</span>
          <span className="trip-count__hint">app passengers on board</span>
        </div>
      </div>

      <InlineError message={actionError} />

      <div className="trip-card__actions">
        <Link
          to={`/driver/trip/${encodeURIComponent(trip.trip_id)}`}
          className="btn btn--primary btn--full trip-card__open"
        >
          Open console
          <ChevronRight size={17} aria-hidden="true" />
        </Link>
        {canStart && (
          <Button
            variant="secondary"
            full
            icon={trip.status === "scheduled" ? <Play size={16} aria-hidden="true" /> : <RotateCcw size={16} aria-hidden="true" />}
            loading={starting}
            disabled={starting}
            onClick={() => (trip.status === "scheduled" ? onStart(trip) : onStartNew(trip))}
            aria-label={
              trip.status === "scheduled"
                ? `Start trip: ${trip.bus_label} on ${trip.route_code}`
                : `Start a new run: ${trip.bus_label} on ${trip.route_code}`
            }
          >
            {trip.status === "scheduled" ? "Start trip" : "Start new run"}
          </Button>
        )}
      </div>
    </article>
  );
}
