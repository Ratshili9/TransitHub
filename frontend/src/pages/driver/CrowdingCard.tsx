import { useEffect, useRef, useState } from "react";
import type { LucideIcon } from "lucide-react";
import { Armchair, Check, CheckCircle2, Info, PersonStanding, TriangleAlert, Users } from "lucide-react";
import { CrowdingPill, Spinner } from "../../components/ui";
import { api } from "../../lib/api";
import { crowdingInfo } from "../../lib/format";
import type { Crowding, DriverManifest } from "../../lib/types";
import {
  clampPercent,
  crowdingBarColor,
  driverErrorText,
  InlineError,
  safeCount,
} from "./driverUi";

interface CrowdOption {
  value: Crowding;
  label: string;
  hint: string;
  Icon: LucideIcon;
}

const OPTIONS: CrowdOption[] = [
  { value: "seats", label: "Seats available", hint: "There should be a seat for everyone", Icon: Armchair },
  { value: "standing", label: "Standing only", hint: "Seats taken — standing is allowed", Icon: PersonStanding },
  { value: "full", label: "Full", hint: "No more room on this bus", Icon: Users },
];

/**
 * Driver-reported crowding. Honest framing: this is what passengers see on the
 * map/route pages, and it is staff-reported — while the load bar is an estimate.
 */
export default function CrowdingCard({
  manifest,
  refresh,
  notify,
}: {
  manifest: DriverManifest;
  refresh: () => Promise<unknown>;
  notify: (message: string) => void;
}) {
  const { trip, summary } = manifest;
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const savedTimer = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (savedTimer.current !== null) window.clearTimeout(savedTimer.current);
    },
    []
  );

  const status = trip.status;
  const canSet = status === "running" || status === "suspended";
  const crowding: Crowding = summary?.crowding ?? trip.crowding ?? "seats";
  const pct = clampPercent(summary?.occupancy_percent ?? trip.occupancy_percent);
  const onboard = safeCount(summary?.onboard ?? trip.onboard);
  const capacity = safeCount(summary?.capacity ?? trip.capacity);
  const almostFull = crowding === "standing" && pct >= 80;

  const choose = async (value: Crowding) => {
    if (!canSet || saving || value === crowding) return;
    setError(null);
    setSaved(false);
    if (savedTimer.current !== null) {
      window.clearTimeout(savedTimer.current);
      savedTimer.current = null;
    }
    setSaving(true);
    try {
      await api.setCrowding(trip.trip_id, value);
      await refresh();
      setSaved(true);
      savedTimer.current = window.setTimeout(() => {
        setSaved(false);
        savedTimer.current = null;
      }, 3500);
      notify(`Crowding updated — passengers now see “${crowdingInfo(value, pct).label}”.`);
    } catch (err) {
      setError(driverErrorText(err));
      void refresh();
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="dc-card" aria-labelledby="crowding-title">
      <div className="dc-head">
        <span className="dc-head__icon" aria-hidden="true">
          <Armchair size={18} />
        </span>
        <div className="grow">
          <span className="eyebrow">What passengers see</span>
          <h2 id="crowding-title" className="dc-title">
            How full is the bus?
          </h2>
        </div>
      </div>
      <p className="dc-lead">
        This is what passengers see on the map and route pages. Set it from what you see on the bus — it&apos;s your
        report, not a sensor.
      </p>

      <div className="crowd-now">
        <div className="crowd-now__top">
          <span className="crowd-now__eyebrow">
            {canSet
              ? "Passengers currently see"
              : status === "completed"
                ? "Crowding at the end of the run"
                : "Crowding when the run starts"}
          </span>
          <span className="crowd-saving" role="status" aria-live="polite">
            {saving ? (
              <>
                <Spinner size={13} /> Saving…
              </>
            ) : saved ? (
              <>
                <CheckCircle2 size={14} aria-hidden="true" /> Saved
              </>
            ) : null}
          </span>
        </div>
        <div className="crowd-now__pillrow">
          <CrowdingPill crowding={crowding} occupancyPercent={pct} />
          <span className="crowd-now__pct">{pct}% estimated full</span>
        </div>
        <div
          className="occ-bar occ-bar--lg"
          role="img"
          aria-label={`Estimated load ${pct}% — ${onboard} on board, capacity ${capacity}`}
        >
          <span
            className="occ-bar__fill"
            style={{ width: `${pct}%`, background: crowdingBarColor(crowding, pct) }}
          />
        </div>
        <div className="crowd-now__meta">
          <span>
            <strong>{onboard}</strong> on board (est.)
          </span>
          <span>capacity {capacity}</span>
        </div>
      </div>

      {almostFull && (
        <p className="crowd-almost">
          <TriangleAlert size={15} aria-hidden="true" />
          <span>
            <strong>Almost full</strong> — standing is reported and the estimated load is {pct}% (80% or more), so
            passengers see the &ldquo;Almost full&rdquo; warning.
          </span>
        </p>
      )}

      <div className="crowd-opts" role="group" aria-label="Report how full the bus is">
        {OPTIONS.map(({ value, label, hint, Icon }) => {
          const selected = crowding === value;
          return (
            <button
              key={value}
              type="button"
              className={`crowd-opt ${selected ? "is-selected" : ""}`}
              aria-pressed={selected}
              disabled={!canSet || saving}
              onClick={() => void choose(value)}
            >
              <span className="crowd-opt__icon" aria-hidden="true">
                <Icon size={19} />
              </span>
              <span className="crowd-opt__text">
                <span className="crowd-opt__label">{label}</span>
                <span className="crowd-opt__hint">{hint}</span>
              </span>
              <span className="crowd-opt__check" aria-hidden="true">
                {selected && <Check size={15} />}
              </span>
            </button>
          );
        })}
      </div>

      {!canSet && (
        <p className="dc-note">
          <Info size={14} aria-hidden="true" />
          <span>
            {status === "completed"
              ? "This run has ended. Crowding can be updated again once a new run is started."
              : "Crowding can be updated once the trip is running (or while it's paused)."}
          </span>
        </p>
      )}

      <InlineError message={error} />
      <p className="dc-hint">
        On-board estimate = boarded app passengers + walk-ups − walk-ups alighted. Crowding is what you report, not a
        sensor reading.
      </p>
    </section>
  );
}
