import { useCallback, useEffect, useRef, useState } from "react";
import {
  Check,
  Clock,
  CloudOff,
  Copy,
  Globe2,
  KeyRound,
  Plus,
  RefreshCw,
  Star,
  TriangleAlert,
  UserCheck,
  UserPlus,
  UserX,
  UsersRound,
} from "lucide-react";
import { Badge, Button, ErrorState, Skeleton } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import { usePolling } from "../../lib/hooks";
import { formatNumber } from "../../lib/format";
import type { DriverAdmin, Operator, OperatorFleetRow } from "../../lib/types";
import AddDriverModal from "./AddDriverModal";
import ConfirmDialog from "./ConfirmDialog";
import { driverStatusMeta, initialsOf } from "./operatorMeta";

type Tone = "success" | "error";
type ConfirmKind = "rotate" | "deactivate" | "activate";

export interface DriversViewProps {
  operator: Operator;
  fleet: OperatorFleetRow[];
  notify: (message: string, tone?: Tone) => void;
  /** Refresh the overview so fleet rows show updated driver names. */
  onChanged: () => Promise<unknown>;
  onAuthLost: (caught?: unknown) => void;
}

function DriversSkeleton() {
  return (
    <div className="op-drivers" role="status" aria-live="polite" aria-label="Loading drivers">
      <span className="sr-only">Loading driver team…</span>
      <div className="op-strip op-strip--skeleton" aria-hidden="true">
        {Array.from({ length: 4 }).map((_, index) => (
          <div key={index} className="op-strip__item">
            <Skeleton width={80} height={10} />
            <Skeleton width={54} height={24} />
            <Skeleton width={120} height={10} />
          </div>
        ))}
      </div>
      <div className="op-drivergrid" aria-hidden="true">
        {Array.from({ length: 4 }).map((_, index) => (
          <div key={index} className="op-driver op-driver--skeleton">
            <div className="op-driver__head">
              <Skeleton width={46} height={46} radius={14} />
              <div className="op-skelcard__lines">
                <Skeleton width={130} height={16} />
                <Skeleton width={170} height={11} />
              </div>
            </div>
            <Skeleton width="92%" height={11} />
            <Skeleton width="70%" height={11} />
            <Skeleton width="100%" height={56} radius={12} />
            <Skeleton width="100%" height={46} radius={12} />
            <div className="op-driver__actions">
              <Skeleton width={112} height={44} radius={999} />
              <Skeleton width={112} height={44} radius={999} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * Drivers workspace: company driver team, access codes, trip assignment and
 * activation. Backed by /api/operator/drivers + /api/operator/trips/{id}/assign-driver.
 */
export default function DriversView({ operator, fleet, notify, onChanged, onAuthLost }: DriversViewProps) {
  const { data, error, loading, refresh } = usePolling<{ drivers: DriverAdmin[] }>(() => api.getOperatorDrivers(), 6000);
  const drivers = data?.drivers ?? [];

  const [addOpen, setAddOpen] = useState(false);
  const [confirm, setConfirm] = useState<{ kind: ConfirmKind; driver: DriverAdmin } | null>(null);
  const [busy, setBusy] = useState<{ id: string; kind: "assign" | "rotate" | "status" } | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const copiedTimer = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (copiedTimer.current) window.clearTimeout(copiedTimer.current);
    },
    []
  );

  const authFailed = Boolean(error && isAuthError(error as unknown as ApiError));
  useEffect(() => {
    if (error && isAuthError(error as unknown as ApiError)) onAuthLost(error);
  }, [error, onAuthLost]);

  const retry = useCallback(async () => {
    if (retrying) return;
    setRetrying(true);
    try {
      await refresh();
    } finally {
      setRetrying(false);
    }
  }, [refresh, retrying]);

  const handleCreated = useCallback(
    async (driver: DriverAdmin) => {
      setAddOpen(false);
      notify(`Driver added — ${driver.name}. Access code ${driver.access_code}.`);
      await Promise.all([refresh(), onChanged()]);
    },
    [notify, refresh, onChanged]
  );

  async function copyCode(driver: DriverAdmin) {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("Clipboard unavailable");
      await navigator.clipboard.writeText(driver.access_code);
      setCopiedId(driver.id);
      if (copiedTimer.current) window.clearTimeout(copiedTimer.current);
      copiedTimer.current = window.setTimeout(() => setCopiedId(null), 1900);
      notify(`Access code for ${driver.name} copied.`);
    } catch {
      notify(`Couldn't copy automatically — the code for ${driver.name} is ${driver.access_code}.`, "error");
    }
  }

  async function handleAssign(driver: DriverAdmin, value: string) {
    if (busy) return;
    const currentTripIds = driver.trips.map((trip) => trip.trip_id);
    if (value === "" && currentTripIds.length === 0) return;
    if (value !== "" && currentTripIds.length === 1 && currentTripIds[0] === value) return;

    setBusy({ id: driver.id, kind: "assign" });
    try {
      if (value === "") {
        for (const tripId of currentTripIds) await api.assignDriver(tripId, null);
        notify(`${driver.name} unassigned — they'll see no trips on their console.`);
      } else {
        const previousDriver = fleet.find((row) => row.trip_id === value)?.driver_name;
        for (const tripId of currentTripIds) {
          if (tripId !== value) await api.assignDriver(tripId, null);
        }
        await api.assignDriver(value, driver.id);
        const trip = fleet.find((row) => row.trip_id === value);
        const where = trip ? `${trip.route_code} · ${trip.bus_label}` : "the selected trip";
        const replaces =
          previousDriver && previousDriver !== "Unassigned" && previousDriver !== driver.name
            ? ` Replaces ${previousDriver}, who becomes unassigned.`
            : "";
        notify(`${driver.name} assigned to ${where}.${replaces}`);
      }
      await Promise.all([refresh(), onChanged()]);
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        onAuthLost(caught);
        return;
      }
      notify(
        caught instanceof ApiError ? caught.message : "We couldn't update the trip assignment. Please try again.",
        "error"
      );
    } finally {
      setBusy(null);
    }
  }

  async function handleConfirm() {
    if (!confirm || busy) return;
    const { kind, driver } = confirm;
    setBusy({ id: driver.id, kind: kind === "rotate" ? "rotate" : "status" });
    try {
      if (kind === "rotate") {
        const response = await api.rotateDriverCode(driver.id);
        notify(`New access code for ${driver.name}: ${response.driver.access_code}. The old code no longer works.`);
      } else if (kind === "deactivate") {
        await api.updateDriver(driver.id, { status: "inactive" });
        notify(`${driver.name} deactivated — trips unassigned and sign-in blocked.`);
      } else {
        await api.updateDriver(driver.id, { status: "active" });
        notify(`${driver.name} reactivated — they can sign in again with their access code.`);
      }
      setConfirm(null);
      await Promise.all([refresh(), onChanged()]);
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        onAuthLost(caught);
        return;
      }
      notify(caught instanceof ApiError ? caught.message : "That didn't work. Please try again.", "error");
    } finally {
      setBusy(null);
    }
  }

  const confirmBusy = Boolean(confirm && busy && busy.id === confirm.driver.id);
  const confirmCopy = (() => {
    if (!confirm) return null;
    const driver = confirm.driver;
    if (confirm.kind === "rotate") {
      return {
        title: "Rotate access code?",
        body: (
          <>
            Generate a new 6-digit code for <strong>{driver.name}</strong>? Their old code stops working immediately and any
            signed-in driver sessions end. Their trip assignments stay the same.
          </>
        ),
        label: "Rotate code",
        tone: "primary" as const,
        icon: <KeyRound size={18} />,
      };
    }
    if (confirm.kind === "deactivate") {
      return {
        title: `Deactivate ${driver.name}?`,
        body: (
          <>
            Their trips will be <strong>unassigned</strong> and they <strong>won't be able to sign in</strong> until you
            reactivate them. Reports and history stay on record.
          </>
        ),
        label: "Deactivate driver",
        tone: "danger" as const,
        icon: <TriangleAlert size={18} />,
      };
    }
    return {
      title: `Activate ${driver.name}?`,
      body: (
        <>
          <strong>{driver.name}</strong> will be able to sign in with their access code again. Assign them to a bus so they
          see a trip on their console.
        </>
      ),
      label: "Activate driver",
      tone: "primary" as const,
      icon: <UserCheck size={18} />,
    };
  })();

  if (!data) {
    if (loading || authFailed) return <DriversSkeleton />;
    return (
      <section className="op-card">
        <ErrorState
          title="We couldn't load your drivers"
          message={error?.message || "The driver team is unavailable right now. Check the connection and try again."}
          onRetry={() => void retry()}
        />
      </section>
    );
  }

  const activeCount = drivers.filter((driver) => driver.status === "active").length;
  const assignedCount = drivers.filter((driver) => (driver.trip ?? driver.trips[0] ?? null) !== null).length;
  const unassignedCount = drivers.length - assignedCount;

  return (
    <div className="op-drivers">
      <section className="op-strip" aria-label="Driver team summary">
        <div className="op-strip__item">
          <span className="op-strip__label">Drivers on the team</span>
          <span className="op-strip__value">{formatNumber(drivers.length)}</span>
          <span className="op-strip__hint">People who can drive for {operator.short_name}</span>
        </div>
        <div className="op-strip__item">
          <span className="op-strip__label">Active</span>
          <span className="op-strip__value">{formatNumber(activeCount)}</span>
          <span className="op-strip__hint">Can sign in with their code right now</span>
        </div>
        <div className="op-strip__item">
          <span className="op-strip__label">Assigned to a bus</span>
          <span className="op-strip__value">{formatNumber(assignedCount)}</span>
          <span className="op-strip__hint">Will see their trip on the driver console</span>
        </div>
        <div className="op-strip__item">
          <span className="op-strip__label">Unassigned</span>
          <span className="op-strip__value">{formatNumber(unassignedCount)}</span>
          <span className="op-strip__hint">
            {unassignedCount > 0 ? "No trips on their console until assigned" : "Every driver has a trip"}
          </span>
        </div>
      </section>

      {error && !authFailed && (
        <div className="op-inlinewarn" role="status">
          <CloudOff size={15} aria-hidden="true" />
          <span>Live driver updates are paused — showing the last loaded team.</span>
          <button type="button" className="op-linkbtn" onClick={() => void retry()} disabled={retrying}>
            {retrying ? "Retrying…" : "Retry"}
          </button>
        </div>
      )}

      <section className="op-card op-drivers-card" aria-labelledby="op-drivers-title">
        <header className="op-card__head">
          <div>
            <div className="op-card__eyebrow">Team</div>
            <h2 className="op-card__title" id="op-drivers-title">
              Driver team
            </h2>
            <p className="op-card__sub">
              Drivers belong to your company and sign in with a 6-digit code. Assign a driver to a bus so they see that trip
              on their console.
            </p>
          </div>
          <Button
            type="button"
            variant="primary"
            icon={<Plus size={16} aria-hidden="true" />}
            onClick={() => setAddOpen(true)}
          >
            Add driver
          </Button>
        </header>

        {drivers.length === 0 ? (
          <div className="op-empty">
            <span className="op-empty__icon" aria-hidden="true">
              <UsersRound size={24} />
            </span>
            <div>
              <div className="op-empty__title">No drivers yet</div>
              <div className="op-empty__desc">
                Add your first driver so they can sign in with a 6-digit code and see their assigned trip on the driver
                console.
              </div>
              <div className="op-empty__action">
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  icon={<UserPlus size={15} aria-hidden="true" />}
                  onClick={() => setAddOpen(true)}
                >
                  Add your first driver
                </Button>
              </div>
            </div>
          </div>
        ) : (
          <div className="op-drivergrid">
            {drivers.map((driver) => {
              const status = driverStatusMeta(driver.status);
              const assigned = driver.trip ?? driver.trips[0] ?? null;
              const isBusy = busy?.id === driver.id;
              const isCopied = copiedId === driver.id;
              const isInactive = driver.status === "inactive";
              return (
                <article
                  key={driver.id}
                  className={`op-driver ${isInactive ? "op-driver--inactive" : ""}`.trim()}
                  aria-labelledby={`op-driver-name-${driver.id}`}
                  aria-busy={isBusy || undefined}
                >
                  <div className="op-driver__head">
                    <span className="op-driver__avatar" aria-hidden="true">
                      {initialsOf(driver.name)}
                    </span>
                    <div className="op-driver__id">
                      <h3 className="op-driver__name" id={`op-driver-name-${driver.id}`}>
                        {driver.name}
                      </h3>
                      <div className="op-driver__meta">
                        <Badge tone={status.tone} dot>
                          {status.label}
                        </Badge>
                        <span className="op-driver__exp">
                          <Clock size={12} aria-hidden="true" />
                          {driver.experience_years} {driver.experience_years === 1 ? "yr" : "yrs"} driving
                        </span>
                        <span className="op-driver__rating" title="Demo rating — fictional data">
                          <Star size={12} aria-hidden="true" /> {driver.rating.toFixed(1)}
                          <span className="op-driver__ratingnote">demo rating</span>
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="op-driver__langs">
                    <Globe2 size={13} aria-hidden="true" />
                    <span>{driver.languages.length > 0 ? driver.languages.join(" · ") : "English"}</span>
                  </div>

                  {driver.bio && <p className="op-driver__bio">{driver.bio}</p>}

                  <div className="op-driver__coderow">
                    <div className="op-driver__codebox">
                      <span className="op-driver__codelabel">
                        <KeyRound size={13} aria-hidden="true" /> Sign-in code
                      </span>
                      <span className="op-driver__codeval mono" aria-label={`Access code ${driver.access_code.split("").join(" ")}`}>
                        {driver.access_code}
                      </span>
                    </div>
                    <button
                      type="button"
                      className={`op-copybtn ${isCopied ? "is-copied" : ""}`.trim()}
                      onClick={() => void copyCode(driver)}
                      aria-label={isCopied ? `Copied access code for ${driver.name}` : `Copy access code for ${driver.name}`}
                      title={isCopied ? "Copied" : "Copy code"}
                    >
                      {isCopied ? <Check size={17} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
                    </button>
                  </div>
                  {isInactive && (
                    <p className="op-driver__inactive">
                      <TriangleAlert size={13} aria-hidden="true" /> Inactive — this code can't be used to sign in.
                    </p>
                  )}

                  <div className="op-driver__assign">
                    <label className="op-metro-label" htmlFor={`op-assign-${driver.id}`}>
                      Assigned trip
                    </label>
                    <select
                      id={`op-assign-${driver.id}`}
                      className="input select op-assign__select"
                      value={assigned?.trip_id ?? ""}
                      disabled={isBusy || fleet.length === 0}
                      onChange={(event) => void handleAssign(driver, event.target.value)}
                      aria-label={`Assign ${driver.name} to a trip`}
                      aria-describedby={`op-assign-hint-${driver.id}`}
                    >
                      <option value="">Not assigned — no trip on their console</option>
                      {fleet.map((row) => (
                        <option key={row.trip_id} value={row.trip_id}>
                          {row.route_code} · {row.bus_label} —{" "}
                          {row.driver_name === "Unassigned" ? "unassigned" : row.driver_name}
                        </option>
                      ))}
                    </select>
                    <p className="op-field__hint" id={`op-assign-hint-${driver.id}`}>
                      {assigned
                        ? `Currently on ${assigned.route_code} · ${assigned.bus_label} — ${assigned.route_name}. Choosing another trip moves them; assigning replaces that bus's current driver.`
                        : "Not assigned to a bus yet. Choosing a trip puts it on their driver console (and replaces that bus's current driver)."}
                    </p>
                  </div>

                  <div className="op-driver__actions">
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      icon={<KeyRound size={14} aria-hidden="true" />}
                      loading={isBusy && busy?.kind === "rotate"}
                      disabled={isBusy}
                      onClick={() => setConfirm({ kind: "rotate", driver })}
                      aria-label={`Rotate access code for ${driver.name}`}
                    >
                      Rotate code
                    </Button>
                    {isInactive ? (
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        icon={<UserCheck size={14} aria-hidden="true" />}
                        loading={isBusy && busy?.kind === "status"}
                        disabled={isBusy}
                        onClick={() => setConfirm({ kind: "activate", driver })}
                        aria-label={`Activate ${driver.name}`}
                      >
                        Activate
                      </Button>
                    ) : (
                      <Button
                        type="button"
                        variant="danger-soft"
                        size="sm"
                        icon={<UserX size={14} aria-hidden="true" />}
                        loading={isBusy && busy?.kind === "status"}
                        disabled={isBusy}
                        onClick={() => setConfirm({ kind: "deactivate", driver })}
                        aria-label={`Deactivate ${driver.name}`}
                      >
                        Deactivate
                      </Button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}

        <p className="op-drivers__note">
          <strong>Demo data:</strong> drivers, bios and ratings are fictional. Access codes are shared company credentials,
          not personal logins — rotate a code if it's been shared too widely. A driver only sees trips assigned to them.
        </p>
      </section>

      {addOpen && (
        <AddDriverModal
          operatorName={operator.name}
          fleet={fleet}
          onClose={() => setAddOpen(false)}
          onCreated={handleCreated}
          onAuthLost={onAuthLost}
        />
      )}

      {confirm && confirmCopy && (
        <ConfirmDialog
          open
          title={confirmCopy.title}
          body={confirmCopy.body}
          confirmLabel={confirmCopy.label}
          tone={confirmCopy.tone}
          icon={confirmCopy.icon}
          busy={confirmBusy}
          onCancel={() => {
            if (!confirmBusy) setConfirm(null);
          }}
          onConfirm={() => void handleConfirm()}
        />
      )}
    </div>
  );
}
