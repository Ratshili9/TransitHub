import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, FlaskConical, Info, Siren, UserRound } from "lucide-react";
import { BackButton, ErrorState, RouteBadge, Skeleton, Toast } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import { useDocumentTitle, usePolling } from "../../lib/hooks";
import type { DriverManifest } from "../../lib/types";
import TripControlCard from "./TripControlCard";
import { ExpectedAlightings, ManifestSection } from "./ManifestSection";
import WalkupCard from "./WalkupCard";
import CrowdingCard from "./CrowdingCard";
import IncidentCard from "./IncidentCard";
import { PausedBanner, TripStatusBadge } from "./driverUi";
import { useDriverSession } from "./driverSession";

function TripSkeleton() {
  return (
    <div className="trip-skel" aria-busy="true">
      <span className="sr-only">Loading trip console…</span>
      <div className="trip-skel__row">
        <Skeleton width={48} height={48} radius="50%" />
        <div className="grow">
          <Skeleton width="46%" height={13} />
          <div style={{ marginTop: 8 }}>
            <Skeleton width="62%" height={30} />
          </div>
          <div style={{ marginTop: 8 }}>
            <Skeleton width="72%" height={12} />
          </div>
        </div>
      </div>
      <div className="driver-skel__card trip-skel__control">
        <div className="row between">
          <Skeleton width="30%" height={11} />
          <Skeleton width="28%" height={11} />
        </div>
        <Skeleton width="52%" height={30} />
        <Skeleton width="86%" height={12} />
        <Skeleton width="100%" height={72} radius={16} />
        <Skeleton width="100%" height={9} radius={999} />
        <Skeleton width="100%" height={54} radius={999} />
      </div>
      <div className="driver-skel__card">
        <div className="row">
          <Skeleton width={38} height={38} radius={12} />
          <div className="grow">
            <Skeleton width="36%" height={10} />
            <div style={{ marginTop: 6 }}>
              <Skeleton width="64%" height={18} />
            </div>
          </div>
        </div>
        <Skeleton width="55%" height={32} radius={12} />
      </div>
      {[0, 1].map((i) => (
        <div key={i} className="driver-skel__card">
          <div className="row">
            <Skeleton width={34} height={34} radius={11} />
            <div className="grow">
              <Skeleton width="42%" height={15} />
              <div style={{ marginTop: 6 }}>
                <Skeleton width="30%" height={10} />
              </div>
            </div>
          </div>
          <Skeleton width="100%" height={150} radius={18} />
        </div>
      ))}
    </div>
  );
}

export default function DriverTripPage() {
  const { tripId = "" } = useParams<{ tripId: string }>();
  // Keyed so switching trips resets polling data and local UI state.
  return <DriverTripConsole key={tripId} tripId={tripId} />;
}

function DriverTripConsole({ tripId }: { tripId: string }) {
  const poll = usePolling<DriverManifest>(() => api.getManifest(tripId), 2000, Boolean(tripId));
  const { data: manifest, error, loading, lastUpdated, refresh } = poll;
  const { authLost } = useDriverSession();
  const [toast, setToast] = useState<string | null>(null);
  const toastTimer = useRef<number | null>(null);

  // Session expired / revoked → back to driver sign-in.
  useEffect(() => {
    if (error && isAuthError(error)) {
      authLost("Your session ended. Please sign in again.");
    }
  }, [error, authLost]);

  useEffect(
    () => () => {
      if (toastTimer.current !== null) window.clearTimeout(toastTimer.current);
    },
    []
  );

  const notify = useCallback((message: string) => {
    setToast(message);
    if (toastTimer.current !== null) window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => {
      setToast(null);
      toastTimer.current = null;
    }, 3600);
  }, []);

  useDocumentTitle(manifest ? `${manifest.trip.bus_label} · Driver console` : "Driver console");

  const notFound = error instanceof ApiError && error.status === 404;
  const forbidden =
    error instanceof ApiError &&
    (error.code === "NOT_YOUR_TRIP" || (error.status === 403 && !isAuthError(error)));

  if (!manifest) {
    if (loading) {
      return (
        <div className="page driver-page trip-page">
          <TripSkeleton />
        </div>
      );
    }
    if (notFound) {
      return (
        <div className="page driver-page trip-page">
          <div className="trip-backrow">
            <BackButton to="/driver" plain label="Back to driver console" />
            <span className="trip-backrow__label">All trips</span>
          </div>
          <div className="driver-state-card">
            <ErrorState
              title="Trip not found"
              message="We couldn't find that bus trip. It may have been removed, or the link may be wrong."
            />
            <div className="driver-state-actions">
              <Link to="/driver" className="btn btn--primary">
                Back to driver console
              </Link>
            </div>
          </div>
        </div>
      );
    }
    if (forbidden) {
      return (
        <div className="page driver-page trip-page">
          <div className="trip-backrow">
            <BackButton to="/driver" plain label="Back to driver console" />
            <span className="trip-backrow__label">All trips</span>
          </div>
          <div className="driver-state-card">
            <ErrorState
              title="This trip isn't assigned to you"
              message="Only the driver assigned to this bus can open its console. Sign in with the code for the bus you're driving, or ask your operator to assign the trip to you."
            />
            <div className="driver-state-actions">
              <Link to="/driver" className="btn btn--primary">
                Back to my trips
              </Link>
            </div>
          </div>
        </div>
      );
    }
    return (
      <div className="page driver-page trip-page">
        <div className="trip-backrow">
          <BackButton to="/driver" plain label="Back to driver console" />
          <span className="trip-backrow__label">All trips</span>
        </div>
        <div className="driver-state-card">
          <ErrorState
            title="Can't load this trip"
            message={error?.message || "We couldn't reach the driver service. Check the connection and try again."}
            onRetry={() => void refresh()}
          />
        </div>
      </div>
    );
  }

  const { trip, route } = manifest;
  const routeColor = route?.color || trip.route_color || "#33b48a";
  const paused = Boolean(error);

  return (
    <div className="page driver-page trip-page">
      <header className="trip-head">
        <div className="trip-head__row">
          <BackButton to="/driver" plain label="Back to driver console" />
          <div className="trip-head__route">
            <RouteBadge code={route?.code || trip.route_code || "—"} color={routeColor} />
            <div className="trip-head__routetext">
              <span className="trip-head__routename">{route?.name || trip.route_name}</span>
              <span className="trip-head__operator">{route?.operator_name || trip.operator_name}</span>
            </div>
          </div>
          <TripStatusBadge status={trip.status} />
        </div>
        <div className="trip-head__main">
          <h1 className="trip-title">{trip.bus_label}</h1>
          <p className="trip-head__meta">
            <span className="mono trip-head__reg">{trip.registration}</span>
            <span aria-hidden="true">·</span>
            <UserRound size={14} aria-hidden="true" />
            <span>{trip.driver && trip.driver.id ? trip.driver.name : "Driver not assigned"}</span>
            {trip.driver && trip.driver.id && trip.driver.experience_years > 0 && (
              <>
                <span aria-hidden="true">·</span>
                <span>{trip.driver.experience_years} yrs driving</span>
              </>
            )}
          </p>
        </div>
        <p className="trip-demo">
          <FlaskConical size={13} aria-hidden="true" />
          <span>
            Demo simulation · bus position and ETAs are simulated; on-board numbers are estimates.
          </span>
        </p>
      </header>

      {paused && <PausedBanner lastUpdated={lastUpdated} onRetry={refresh} />}

      {trip.status === "suspended" && (
        <div className="susp-banner" role="status">
          <span className="susp-banner__icon" aria-hidden="true">
            <Siren size={18} />
          </span>
          <div className="grow">
            <strong>Trip suspended</strong>
            <p>
              The bus is paused on the map and passengers can see the active alert. Resume when it&apos;s safe to
              continue, or end the run.
            </p>
          </div>
        </div>
      )}

      <div className="trip-console">
        <TripControlCard
          manifest={manifest}
          lastUpdated={lastUpdated}
          paused={paused}
          refresh={refresh}
          notify={notify}
        />
        <ExpectedAlightings manifest={manifest} />
        <ManifestSection manifest={manifest} refresh={refresh} notify={notify} />
        <WalkupCard manifest={manifest} refresh={refresh} notify={notify} />
        <CrowdingCard manifest={manifest} refresh={refresh} notify={notify} />
        <IncidentCard manifest={manifest} refresh={refresh} notify={notify} />
      </div>

      <footer className="trip-foot">
        <p className="dh-footnote">
          <Info size={13} aria-hidden="true" />
          <span>
            On-board figures are estimates: boarded app passengers + walk-ups counted by drivers − walk-ups alighted.
            Crowding is staff-reported. Manifest shows pass reference, group size and stops only — no personal details.
          </span>
        </p>
        <div className="trip-foot__row">
          <Link to="/driver" className="dh-link">
            <ArrowLeft size={14} aria-hidden="true" /> All trips
          </Link>
          <span className="dh-pilot">TransitHub · Limpopo pilot v0.2 · Simulated buses</span>
        </div>
      </footer>

      <Toast message={toast} />
    </div>
  );
}
