import { useCallback, useState } from "react";
import type { CSSProperties } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CircleCheck,
  Info,
  Play,
  RefreshCw,
  RotateCcw,
  Square,
} from "lucide-react";
import { Button } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import { formatEta } from "../../lib/format";
import type { DriverManifest, TripStatus } from "../../lib/types";
import {
  clampPercent,
  ConfirmSheet,
  driverErrorText,
  InlineError,
  LiveUpdated,
  safeCount,
  TripStatusBadge,
} from "./driverUi";

type ActionKind = "start" | "end" | "resume";
type SheetKind = "end" | "start";

const STALE_CODES = new Set(["ALREADY_RUNNING", "TRIP_NOT_RUNNING", "TRIP_NOT_SUSPENDED"]);

const TITLES: Record<TripStatus, { title: string; sub: string }> = {
  running: {
    title: "Trip is running",
    sub: "The bus is moving on the map. Passengers can board with their boarding code.",
  },
  suspended: {
    title: "Paused on the route",
    sub: "The bus is not moving. Resume from this point when it's safe to continue.",
  },
  scheduled: {
    title: "Ready to start",
    sub: "This run hasn't started yet. Starting puts the bus at the first stop and opens boarding.",
  },
  completed: {
    title: "Run ended",
    sub: "This run is closed. Start a new run when you're ready to head out again.",
  },
};

function etaText(etaMinutes: number | null | undefined): string | null {
  if (typeof etaMinutes !== "number" || !Number.isFinite(etaMinutes)) return null;
  if (etaMinutes <= 0) return "arriving now";
  return `in ${formatEta(etaMinutes)}`;
}

export default function TripControlCard({
  manifest,
  lastUpdated,
  paused = false,
  refresh,
  notify,
}: {
  manifest: DriverManifest;
  lastUpdated: number | null;
  paused?: boolean;
  refresh: () => Promise<unknown>;
  notify: (message: string) => void;
}) {
  const { trip, route, passes } = manifest;
  const [action, setAction] = useState<ActionKind | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sheet, setSheet] = useState<SheetKind | null>(null);
  const [sheetError, setSheetError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const routeColor = route?.color || trip.route_color || "#33b48a";
  const status = trip.status;
  const running = status === "running";
  const suspended = status === "suspended";
  const active = running || suspended;
  const firstStop = route?.stops?.[0];
  const lastStop = route?.stops?.[route.stops.length - 1];
  const progressPct = clampPercent((Number.isFinite(trip.progress) ? trip.progress : 0) * 100);
  const completedPax = (passes ?? [])
    .filter((p) => p.status === "completed")
    .reduce((sum, p) => sum + safeCount(p.passengers), 0);
  const copy = TITLES[status] ?? TITLES.scheduled;
  const nextEta = etaText(trip.next_stop?.eta_minutes);

  const manualRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      await refresh();
    } finally {
      setRefreshing(false);
    }
  }, [refresh]);

  const openSheet = (kind: SheetKind) => {
    setError(null);
    setSheetError(null);
    setSheet(kind);
  };

  const closeSheet = () => {
    if (action !== null) return;
    setSheet(null);
    setSheetError(null);
  };

  const act = async (kind: ActionKind, inSheet = false) => {
    if (action !== null) return;
    setAction(kind);
    setError(null);
    if (inSheet) setSheetError(null);
    try {
      if (kind === "start") await api.startTrip(trip.trip_id);
      else if (kind === "end") await api.endTrip(trip.trip_id);
      else await api.resumeTrip(trip.trip_id);
      await refresh();
      setSheet(null);
      setSheetError(null);
      if (kind === "start") {
        notify(status === "completed" ? `New run started — ${trip.bus_label} is back on the road.` : "Trip started — passengers can board now.");
      } else if (kind === "end") {
        notify("Run ended. Active passes expired and on-board passes completed.");
      } else {
        notify("Trip resumed — the bus is moving again.");
      }
    } catch (err) {
      const code = err instanceof ApiError ? err.code : "";
      const message = driverErrorText(err);
      void refresh();
      if (inSheet && !STALE_CODES.has(code)) {
        // Network or unexpected error: keep the sheet open so the driver can retry.
        setSheetError(message);
      } else {
        // The trip moved on without us (already running / not running / not suspended): close up and show inline.
        setSheet(null);
        setSheetError(null);
        setError(message);
      }
    } finally {
      setAction(null);
    }
  };

  const busy = action !== null;

  return (
    <>
      <section
        className={`control-card control-card--${status}`}
        style={{ "--route-color": routeColor } as CSSProperties}
        aria-labelledby="trip-control-title"
      >
        <div className="control-card__top">
          <span className="eyebrow control-card__eyebrow">Trip control</span>
          <div className="control-card__tools">
            <LiveUpdated lastUpdated={lastUpdated} paused={paused} />
            <button
              type="button"
              className="control-refresh"
              onClick={() => void manualRefresh()}
              disabled={refreshing}
              aria-label="Refresh trip status"
              title="Refresh trip status"
            >
              <RefreshCw size={15} aria-hidden="true" className={refreshing ? "driver-spin" : ""} />
            </button>
          </div>
        </div>

        <h2 id="trip-control-title" className="control-card__title">
          {copy.title}
        </h2>
        <p className="control-card__sub">
          {status === "scheduled" && firstStop
            ? `This run hasn't started yet. Starting puts ${trip.bus_label} at ${firstStop.name} and opens boarding.`
            : copy.sub}
        </p>

        {active && (
          <>
            <div className="control-stops">
              <div className="control-stop">
                <span className="control-stop__label">Now</span>
                <span className="control-stop__name">
                  {trip.current_stop?.name ?? (firstStop ? `Leaving ${firstStop.name}` : "Start of the route")}
                </span>
              </div>
              <ArrowRight size={18} aria-hidden="true" className="control-stops__arrow" />
              <div className="control-stop control-stop--next">
                <span className="control-stop__label">Next stop</span>
                <span className="control-stop__name">
                  {trip.next_stop?.name ?? (lastStop ? `End of the line · ${lastStop.name}` : "End of the line")}
                </span>
                {nextEta && trip.next_stop && <span className="control-stop__eta">{nextEta} · demo clock</span>}
              </div>
            </div>

            <div className="control-progress">
              <div
                className="control-progress__bar"
                role="progressbar"
                aria-label="Progress along the route (demo simulation)"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={progressPct}
              >
                <span style={{ width: `${progressPct}%` }} />
              </div>
              <div className="control-progress__meta">
                <span>{progressPct}% along the route</span>
                <span>{running ? "Bus is moving" : "Bus is paused"}</span>
              </div>
            </div>
          </>
        )}

        {status === "scheduled" && (
          <div className="control-blurb">
            <Info size={16} aria-hidden="true" />
            <span>
              Starting resets this run: walk-ups go back to 0, crowding resets to &ldquo;Seats available&rdquo;, and
              any leftover passes from a previous run are expired.
            </span>
          </div>
        )}

        {status === "completed" && (
          <div className="control-blurb control-blurb--done">
            <CircleCheck size={16} aria-hidden="true" />
            <span>
              This run has ended.{" "}
              {completedPax > 0
                ? `${completedPax} app ${completedPax === 1 ? "passenger" : "passengers"} completed their trip.`
                : "No app passengers completed a trip on this run."}{" "}
              Active passes have expired and walk-ups are cleared for the next run.
            </span>
          </div>
        )}

        <div className="control-actions">
          {running && (
            <>
              <Button
                variant="danger-soft"
                size="lg"
                full
                icon={<Square size={15} aria-hidden="true" />}
                disabled={busy}
                loading={action === "end" && sheet === null}
                onClick={() => openSheet("end")}
              >
                End trip
              </Button>
              <p className="control-hint">Ending closes this run — you&apos;ll be asked to confirm first.</p>
            </>
          )}

          {suspended && (
            <>
              <Button
                variant="primary"
                size="lg"
                full
                icon={<Play size={16} aria-hidden="true" />}
                loading={action === "resume"}
                disabled={busy}
                onClick={() => void act("resume")}
              >
                Resume trip
              </Button>
              <Button
                variant="danger-soft"
                size="lg"
                full
                icon={<Square size={15} aria-hidden="true" />}
                disabled={busy}
                loading={action === "end" && sheet === null}
                onClick={() => openSheet("end")}
              >
                End trip
              </Button>
              <p className="control-hint">Resuming continues from the same point on the route.</p>
            </>
          )}

          {status === "scheduled" && (
            <>
              <Button
                variant="primary"
                size="lg"
                full
                icon={<Play size={16} aria-hidden="true" />}
                loading={action === "start"}
                disabled={busy}
                onClick={() => void act("start")}
              >
                Start trip
              </Button>
              <p className="control-hint">Passengers will see the bus on the map as soon as it starts.</p>
            </>
          )}

          {status === "completed" && (
            <>
              <Button
                variant="primary"
                size="lg"
                full
                icon={<RotateCcw size={16} aria-hidden="true" />}
                disabled={busy}
                onClick={() => openSheet("start")}
              >
                Start new run
              </Button>
              <Link to="/driver" className="btn btn--secondary btn--full control-back">
                Back to all trips
              </Link>
            </>
          )}
        </div>

        <InlineError message={error} />
        {!active && (
          <div className="control-footnote">
            <TripStatusBadge status={status} />
            <span>{status === "completed" ? "Start a new run to get this bus moving again." : "Start the trip to open the manifest actions."}</span>
          </div>
        )}
      </section>

      <ConfirmSheet
        open={sheet === "end"}
        title="End this run?"
        confirmLabel="End trip"
        confirmIcon={<Square size={14} aria-hidden="true" />}
        variant="danger"
        cancelLabel="Keep running"
        loading={action === "end"}
        error={sheetError}
        onConfirm={() => void act("end", true)}
        onClose={closeSheet}
      >
        <p>
          <strong>Active passes will expire and on-board passes will complete.</strong> Passengers who haven&apos;t
          boarded yet will need to buy a new pass on a later bus.
        </p>
        <p>Walk-ups and crowding are cleared when you start the next run. The bus will show as completed on the map.</p>
        <p className="driver-sheet__muted">
          {trip.bus_label} · {trip.route_code} {trip.route_name} · {trip.driver_name}
        </p>
      </ConfirmSheet>

      <ConfirmSheet
        open={sheet === "start"}
        title="Start a new run?"
        confirmLabel="Start new run"
        confirmIcon={<RotateCcw size={14} aria-hidden="true" />}
        variant="primary"
        cancelLabel="Not now"
        loading={action === "start"}
        error={sheetError}
        onConfirm={() => void act("start", true)}
        onClose={closeSheet}
      >
        <p>
          Starting a new run puts <strong>{trip.bus_label}</strong> back at the first stop, resets walk-ups to 0 and
          sets crowding back to &ldquo;Seats available&rdquo;.
        </p>
        <p>Any app passes still active or on board from the previous run will be expired or completed.</p>
        <p className="driver-sheet__muted">
          {trip.route_code} · {trip.route_name} · {trip.registration}
        </p>
      </ConfirmSheet>
    </>
  );
}
