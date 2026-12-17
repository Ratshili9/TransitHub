import { useState } from "react";
import { Info, UserMinus, UserPlus, Users } from "lucide-react";
import { Button } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import type { DriverManifest } from "../../lib/types";
import { driverErrorText, InlineError, safeCount } from "./driverUi";

/**
 * Walk-ups / cash passengers — counted by the driver so the "almost full"
 * estimate stays accurate. Boarding/alighting a walk-up does not touch passes.
 */
export default function WalkupCard({
  manifest,
  refresh,
  notify,
}: {
  manifest: DriverManifest;
  refresh: () => Promise<unknown>;
  notify: (message: string) => void;
}) {
  const { trip, summary } = manifest;
  const [busy, setBusy] = useState<"board" | "alight" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const status = trip.status;
  const canCount = status === "running";
  const onboard = safeCount(summary?.onboard);
  const capacity = safeCount(summary?.capacity);
  const walkupBoardings = safeCount(summary?.walkup_boardings);
  const walkupAlightings = safeCount(summary?.walkup_alightings);

  const record = async (type: "board" | "alight") => {
    if (busy || !canCount) return;
    if (type === "alight" && onboard <= 0) return;
    setError(null);
    setBusy(type);
    try {
      const res = await api.recordWalkup(trip.trip_id, type, 1);
      await refresh();
      const after = safeCount(res?.summary?.onboard);
      notify(
        type === "board"
          ? `+1 walk-up boarded · ${after} estimated on board`
          : `+1 walk-up alighted · ${after} estimated on board`
      );
    } catch (err) {
      const code = err instanceof ApiError ? err.code : "";
      if (code === "NOT_ENOUGH_ONBOARD") {
        setError("No one is estimated on board, so there's no one to alight. Check the manifest or count a boarder first.");
      } else if (code === "TRIP_NOT_RUNNING") {
        setError("The trip isn't running right now, so walk-ups can't be counted. Resume the trip first.");
      } else {
        setError(driverErrorText(err));
      }
      void refresh();
    } finally {
      setBusy(null);
    }
  };

  const inactiveNote =
    status === "suspended"
      ? "Walk-ups can't be counted while the trip is paused. Resume the trip to count them."
      : status === "scheduled"
        ? "Start the trip to count walk-ups."
        : "This run has ended. Start a new run to count walk-ups.";

  return (
    <section className="dc-card" aria-labelledby="walkup-title">
      <div className="dc-head">
        <span className="dc-head__icon dc-head__icon--amber" aria-hidden="true">
          <Users size={18} />
        </span>
        <div className="grow">
          <span className="eyebrow">Walk-ups &amp; cash</span>
          <h2 id="walkup-title" className="dc-title">
            Passengers without the app
          </h2>
        </div>
      </div>
      <p className="dc-lead">
        Count cash and no-phone passengers here so the &ldquo;almost full&rdquo; estimate stays accurate.
      </p>

      <div className="walkup-panel">
        <div className="walkup-now">
          <span className="walkup-now__label">Estimated on board now</span>
          <span className="walkup-now__value">
            {onboard}
            <span> / {capacity}</span>
          </span>
        </div>
        <dl className="walkup-counts">
          <div className="walkup-counts__row">
            <dt>Walk-up boardings</dt>
            <dd>{walkupBoardings}</dd>
          </div>
          <div className="walkup-counts__row">
            <dt>Walk-up alightings</dt>
            <dd>{walkupAlightings}</dd>
          </div>
        </dl>
      </div>

      <div className="walkup-actions">
        <Button
          variant="primary"
          size="lg"
          icon={<UserPlus size={17} aria-hidden="true" />}
          loading={busy === "board"}
          disabled={!canCount || busy !== null}
          onClick={() => void record("board")}
          aria-label="Count one more walk-up passenger boarding"
        >
          +1 boarded
        </Button>
        <Button
          variant="secondary"
          size="lg"
          icon={<UserMinus size={17} aria-hidden="true" />}
          loading={busy === "alight"}
          disabled={!canCount || busy !== null || onboard <= 0}
          onClick={() => void record("alight")}
          aria-label="Count one more walk-up passenger getting off the bus (alighted +1)"
        >
          +1 alighted
        </Button>
      </div>

      {!canCount && (
        <p className="dc-note">
          <Info size={14} aria-hidden="true" />
          <span>{inactiveNote}</span>
        </p>
      )}
      {canCount && onboard <= 0 && (
        <p className="dc-note">
          <Info size={14} aria-hidden="true" />
          <span>No one is estimated on board yet — count boarders first. Alighting is disabled at 0.</span>
        </p>
      )}

      <InlineError message={error} />
      <p className="dc-hint">
        &ldquo;+1 alighted&rdquo; records one person getting off and lowers the estimate by one. On-board estimate =
        boarded app passengers + walk-ups boarded − walk-ups alighted. It&apos;s a guide, not a sensor count.
      </p>
    </section>
  );
}
