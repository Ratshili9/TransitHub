import { useMemo, useState } from "react";
import { CircleCheck, Clock, DoorOpen, Info, MapPin, ScanLine, Ticket } from "lucide-react";
import { Badge, Button } from "../../components/ui";
import { api } from "../../lib/api";
import { formatTime, passStatusInfo } from "../../lib/format";
import type { DriverManifest, Pass } from "../../lib/types";
import { driverErrorText, InlineError, passengersLabel, safeCount, spacedCode } from "./driverUi";

/* ------------------------------------------------------------------ */
/* Expected alightings — the "who gets off where" strip               */
/* ------------------------------------------------------------------ */

export function ExpectedAlightings({ manifest }: { manifest: DriverManifest }) {
  const list = manifest.summary?.expected_alightings ?? [];
  return (
    <section className="alight-card" aria-labelledby="alight-title">
      <div className="alight-card__head">
        <span className="alight-card__icon" aria-hidden="true">
          <MapPin size={18} />
        </span>
        <div className="grow">
          <span className="eyebrow">Expected alightings</span>
          <h2 id="alight-title" className="alight-card__title">
            Where passengers are getting off
          </h2>
        </div>
      </div>
      {list.length > 0 ? (
        <ul className="alight-list" aria-label="Passengers getting off by stop">
          {list.map((item) => {
            const count = safeCount(item.passengers);
            return (
              <li key={item.stop_id} className="alight-chip">
                <span className="alight-chip__pin" aria-hidden="true">
                  <MapPin size={14} />
                </span>
                <span className="alight-chip__name">{item.stop_name}</span>
                <span className="alight-chip__count">
                  {count} getting off
                </span>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="alight-card__empty">No app passengers are due to get off on this run yet.</p>
      )}
      <p className="dc-hint">
        App passengers on board or still to board, grouped by where they get off. Walk-ups aren&apos;t tracked by stop.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* One pass card                                                       */
/* ------------------------------------------------------------------ */

function PassCard({
  pass,
  busy,
  disabled,
  onBoard,
  onAlight,
}: {
  pass: Pass;
  busy: boolean;
  disabled: boolean;
  onBoard: (pass: Pass) => void;
  onAlight: (pass: Pass) => void;
}) {
  const pax = safeCount(pass.passengers);
  const paxText = passengersLabel(pax);
  const info = passStatusInfo(pass.status);
  const isActive = pass.status === "active";
  const isBoarded = pass.status === "boarded";
  const isDone = pass.status === "completed";
  const titleId = `pass-${pass.id}-title`;
  const cls = `pass-card ${isActive ? "pass-card--active" : isBoarded ? "pass-card--boarded" : "pass-card--done"}`;
  const codeSpoken = String(pass.boarding_code ?? "")
    .split("")
    .join(" ");

  return (
    <article className={cls} aria-labelledby={titleId}>
      <div className="pass-card__top">
        <div className="pass-card__main">
          <div id={titleId} className="pass-card__pax">
            <strong>{pax}</strong> {pax === 1 ? "passenger" : "passengers"}
          </div>
          <div className="pass-card__dest">
            <MapPin size={15} aria-hidden="true" />
            <span>
              get off at <strong>{pass.alighting_stop_name}</strong>
            </span>
          </div>
        </div>
        <Badge tone={info.tone} dot={isActive} className="pass-card__badge">
          {info.label}
        </Badge>
      </div>

      <div className="pass-card__ids">
        <div className="pass-code">
          <span className="pass-code__label">Boarding code</span>
          <span className="pass-code__digits" aria-label={`Boarding code ${codeSpoken || "unknown"}`}>
            {spacedCode(pass.boarding_code)}
          </span>
        </div>
        <div className="pass-ref">
          <span className="pass-ref__label">Pass reference</span>
          <span className="pass-ref__value mono">{pass.reference || "—"}</span>
        </div>
      </div>

      {isActive && (
        <div className="pass-card__foot">
          <Button
            variant="primary"
            full
            icon={<ScanLine size={16} aria-hidden="true" />}
            loading={busy}
            disabled={disabled}
            onClick={() => onBoard(pass)}
            aria-label={`Board pass ${pass.reference} for ${paxText} at ${pass.boarding_stop_name}`}
          >
            {busy ? "Boarding…" : `Board ${paxText}`}
          </Button>
        </div>
      )}

      {isBoarded && (
        <div className="pass-card__foot">
          <p className="pass-card__onboardnote">
            <Clock size={13} aria-hidden="true" />
            <span>
              {pass.boarded_at ? `On board since ${formatTime(pass.boarded_at)}. ` : "On board. "}
              Tap Alight when they get off.
            </span>
          </p>
          <Button
            variant="secondary"
            full
            icon={<DoorOpen size={16} aria-hidden="true" />}
            loading={busy}
            disabled={disabled}
            onClick={() => onAlight(pass)}
            aria-label={`Alight pass ${pass.reference} for ${paxText} at ${pass.alighting_stop_name}`}
          >
            {busy ? "Alighting…" : `Alight ${paxText}`}
          </Button>
        </div>
      )}

      {isDone && (
        <p className="pass-card__done">
          <CircleCheck size={14} aria-hidden="true" />
          <span>
            Completed{pass.completed_at ? ` at ${formatTime(pass.completed_at)}` : ""} — got off at{" "}
            {pass.alighting_stop_name}
          </span>
        </p>
      )}

      {!isActive && !isBoarded && !isDone && (
        <p className="pass-card__done">
          <Info size={14} aria-hidden="true" />
          <span>This pass is {pass.status} and can&apos;t be boarded on this run.</span>
        </p>
      )}
    </article>
  );
}

/* ------------------------------------------------------------------ */
/* Manifest grouped by boarding stop                                   */
/* ------------------------------------------------------------------ */

type StopTag = "next" | null;

export function ManifestSection({
  manifest,
  refresh,
  notify,
}: {
  manifest: DriverManifest;
  refresh: () => Promise<unknown>;
  notify: (message: string) => void;
}) {
  const { trip, route, passes } = manifest;
  const stops = useMemo(() => [...(route?.stops ?? [])].sort((a, b) => a.order - b.order), [route]);
  const passList = passes ?? [];
  const [busyPassId, setBusyPassId] = useState<string | null>(null);
  const [passError, setPassError] = useState<{ passId: string; message: string } | null>(null);

  const paxWith = (status: Pass["status"]) =>
    passList.filter((p) => p.status === status).reduce((sum, p) => sum + safeCount(p.passengers), 0);
  const toBoard = paxWith("active");
  const onBoard = paxWith("boarded");
  const completed = paxWith("completed");
  const chipText =
    toBoard && onBoard
      ? `${toBoard} to board · ${onBoard} boarded`
      : toBoard
        ? `${toBoard} to board`
        : onBoard
          ? `${onBoard} boarded`
          : completed
            ? `${completed} completed`
            : "No passes yet";

  const knownStopIds = useMemo(() => new Set(stops.map((s) => s.stop_id)), [stops]);
  const otherPasses = passList.filter((p) => !knownStopIds.has(p.boarding_stop_id));
  const groups = stops
    .map((stop, index) => ({ stop, index, passes: passList.filter((p) => p.boarding_stop_id === stop.stop_id) }))
    .filter((g) => g.passes.length > 0);

  const isLive = trip.status === "running" || trip.status === "suspended";
  const nextStopId = trip.next_stop?.stop_id ?? null;
  // Only tag the upcoming stop: the demo bus loops, so "passed" tags on seeded
  // active passes would flip constantly and add noise rather than help.
  const stopTag = (stopId: string): StopTag => (isLive && nextStopId === stopId ? "next" : null);

  const handleBoard = async (pass: Pass) => {
    if (busyPassId) return;
    setPassError(null);
    setBusyPassId(pass.id);
    try {
      await api.boardPass(trip.trip_id, pass.id);
      await refresh();
      notify(`${passengersLabel(pass.passengers)} boarded · ${pass.reference}`);
    } catch (err) {
      setPassError({ passId: pass.id, message: driverErrorText(err) });
      void refresh();
    } finally {
      setBusyPassId(null);
    }
  };

  const handleAlight = async (pass: Pass) => {
    if (busyPassId) return;
    setPassError(null);
    setBusyPassId(pass.id);
    try {
      await api.alightPass(trip.trip_id, pass.id);
      await refresh();
      notify(`${passengersLabel(pass.passengers)} alighted at ${pass.alighting_stop_name} · ${pass.reference}`);
    } catch (err) {
      setPassError({ passId: pass.id, message: driverErrorText(err) });
      void refresh();
    } finally {
      setBusyPassId(null);
    }
  };

  const busyAny = busyPassId !== null;
  const renderPass = (pass: Pass) => (
    <div key={pass.id} className="pass-slot">
      {passError?.passId === pass.id && <InlineError message={passError.message} />}
      <PassCard
        pass={pass}
        busy={busyPassId === pass.id}
        disabled={busyAny}
        onBoard={handleBoard}
        onAlight={handleAlight}
      />
    </div>
  );

  const passErrorStillListed = passError ? passList.some((p) => p.id === passError.passId) : false;
  const runInactive = trip.status === "scheduled" || trip.status === "completed";
  const activePasses = passList.filter((p) => p.status === "active").length;
  const boardedPasses = passList.filter((p) => p.status === "boarded").length;

  return (
    <section className="console-section" aria-labelledby="manifest-title">
      <div className="console-head">
        <div>
          <span className="eyebrow">Manifest</span>
          <h2 id="manifest-title" className="console-title">
            App passengers by boarding stop
          </h2>
        </div>
      </div>
      <div className="console-subrow">
        <span className="console-chip">{chipText}</span>
        <p className="dc-sub">Group size and stops only — no passenger names or personal details.</p>
      </div>

      {!passErrorStillListed && <InlineError message={passError?.message ?? null} />}

      {runInactive && passList.length > 0 && (
        <p className="dc-note">
          <Info size={14} aria-hidden="true" />
          <span>
            {trip.status === "completed"
              ? "This run has ended — these passes are from the run that just finished."
              : "This run hasn't started yet. Passes bought for this bus will show here."}
          </span>
        </p>
      )}

      {passList.length === 0 ? (
        <div className="manifest-empty">
          <span className="manifest-empty__icon" aria-hidden="true">
            <Ticket size={19} />
          </span>
          <div>
            <strong>No app passengers expected on this run yet</strong>
            <p>
              When someone buys a pass for this bus, they&apos;ll appear here with their boarding stop, group size and
              where they&apos;re getting off. Walk-ups can still be counted below.
            </p>
          </div>
        </div>
      ) : (
        <div className="manifest-list">
          {groups.map(({ stop, index, passes: stopPasses }) => {
            const tag = stopTag(stop.stop_id);
            const headingId = `mstop-${stop.stop_id}`;
            return (
              <section
                key={stop.stop_id}
                className={`manifest-stop manifest-stop--${tag ?? "plain"}`}
                aria-labelledby={headingId}
              >
                <header className="mstop__head">
                  <span className="mstop__num" aria-hidden="true">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <div className="grow">
                    <h3 id={headingId} className="mstop__name">
                      {stop.name}
                    </h3>
                    <p className="mstop__meta">
                      {stop.area ? `${stop.area} · ` : ""}Stop {index + 1} of {stops.length}
                      {tag === "next" ? " · next stop" : ""}
                    </p>
                  </div>
                  {tag === "next" && (
                    <Badge tone="amber" className="mstop__tag">
                      Next stop
                    </Badge>
                  )}
                </header>
                <div className="mstop__passes">{stopPasses.map(renderPass)}</div>
              </section>
            );
          })}

          {otherPasses.length > 0 && (
            <section className="manifest-stop" aria-labelledby="mstop-other">
              <header className="mstop__head">
                <span className="mstop__num" aria-hidden="true">
                  ??
                </span>
                <div className="grow">
                  <h3 id="mstop-other" className="mstop__name">
                    Other boardings
                  </h3>
                  <p className="mstop__meta">Stops not on this route&apos;s list</p>
                </div>
              </header>
              <div className="mstop__passes">{otherPasses.map(renderPass)}</div>
            </section>
          )}

          {toBoard + onBoard === 0 && activePasses + boardedPasses === 0 && (
            <p className="manifest-allDone">
              <CircleCheck size={15} aria-hidden="true" />
              <span>All app passengers on this run have finished their trip.</span>
            </p>
          )}
        </div>
      )}
    </section>
  );
}
