/**
 * Shared driver-console building blocks: status badges, live/paused indicators,
 * confirm sheet, alert rows and incident metadata. Driver-owned helpers.
 */
import { useState } from "react";
import type { ReactNode } from "react";
import {
  CircleAlert,
  CircleCheck,
  Clock,
  CloudOff,
  Info,
  Route as RouteIcon,
  TriangleAlert,
  Wrench,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Badge, Button, LiveDot, Sheet } from "../../components/ui";
import type { BadgeTone } from "../../components/ui";
import { formatRelative } from "../../lib/format";
import { useNow } from "../../lib/hooks";
import type { AlertType, Crowding, ServiceAlert, TripStatus } from "../../lib/types";

/* ------------------------------------------------------------------ */
/* Errors + formatting                                                 */
/* ------------------------------------------------------------------ */

/** Friendly inline text for any thrown API/network error. */
export function driverErrorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Something went wrong. Please try again.";
}

/** 0–100 integer, tolerant of missing/NaN values from the API. */
export function clampPercent(value: number | null | undefined): number {
  const n = typeof value === "number" && Number.isFinite(value) ? value : 0;
  return Math.max(0, Math.min(100, Math.round(n)));
}

/** Non-negative integer, tolerant of missing values. */
export function safeCount(value: number | null | undefined): number {
  return typeof value === "number" && Number.isFinite(value) ? Math.max(0, Math.round(value)) : 0;
}

export function passengersLabel(count: number): string {
  const n = safeCount(count);
  return n === 1 ? "1 passenger" : `${n} passengers`;
}

/** "4821" → "4 8 2 1" for a readable boarding code. */
export function spacedCode(code: string | null | undefined): string {
  const clean = String(code ?? "").replace(/\s+/g, "");
  return clean ? clean.split("").join(" ") : "—";
}

/** Bar colour that matches the crowding label (never colour-only: label is always shown too). */
export function crowdingBarColor(crowding: Crowding | null | undefined, occupancyPercent: number | null | undefined): string {
  if (crowding === "full") return "var(--danger)";
  if (crowding === "standing") return "var(--amber)";
  if (crowding === "seats") return "var(--brand)";
  return clampPercent(occupancyPercent) >= 80 ? "var(--amber)" : "var(--ink-3)";
}

function shortAgo(ts: number, now: number): string {
  const sec = Math.max(0, Math.round((now - ts) / 1000));
  if (sec < 3) return "just now";
  if (sec < 60) return `${sec}s ago`;
  return formatRelative(new Date(ts).toISOString(), now);
}

/* ------------------------------------------------------------------ */
/* Status badge                                                        */
/* ------------------------------------------------------------------ */

const STATUS_TONE: Record<TripStatus, BadgeTone> = {
  running: "green",
  suspended: "amber",
  scheduled: "blue",
  completed: "neutral",
};

/** Always text + icon/dot, never colour alone. */
export function TripStatusBadge({ status }: { status: TripStatus }) {
  const tone = STATUS_TONE[status] ?? "neutral";
  if (status === "running") {
    return (
      <Badge tone={tone} dot className="driver-status">
        Running
      </Badge>
    );
  }
  if (status === "suspended") {
    return (
      <Badge tone={tone} icon={<TriangleAlert aria-hidden="true" />} className="driver-status">
        Suspended
      </Badge>
    );
  }
  if (status === "scheduled") {
    return (
      <Badge tone={tone} icon={<Clock aria-hidden="true" />} className="driver-status">
        Scheduled
      </Badge>
    );
  }
  return (
    <Badge tone={tone} icon={<CircleCheck aria-hidden="true" />} className="driver-status">
      Completed
    </Badge>
  );
}

/* ------------------------------------------------------------------ */
/* Live / paused indicators                                            */
/* ------------------------------------------------------------------ */

/** "Live · updated 2s ago" — re-renders on its own so the console doesn't re-render every second. */
export function LiveUpdated({ lastUpdated, paused = false }: { lastUpdated: number | null; paused?: boolean }) {
  const now = useNow(1000);
  if (paused) {
    return (
      <span className="driver-live driver-live--paused" title="Live updates are paused while the connection recovers">
        <CloudOff size={12} aria-hidden="true" />
        <span>{lastUpdated ? `Updates paused · last update ${shortAgo(lastUpdated, now)}` : "Updates paused"}</span>
      </span>
    );
  }
  return (
    <span className="driver-live" title="Updates every 2 seconds while this screen is open">
      <LiveDot onDark />
      <span>{lastUpdated ? `Live · updated ${shortAgo(lastUpdated, now)}` : "Live · connecting…"}</span>
    </span>
  );
}

/** Small inline banner shown when polling fails but stale data is still on screen. */
export function PausedBanner({
  lastUpdated,
  onRetry,
}: {
  lastUpdated: number | null;
  onRetry: () => Promise<unknown>;
}) {
  const now = useNow(1000);
  const [retrying, setRetrying] = useState(false);
  return (
    <div className="driver-paused" role="status">
      <CloudOff size={16} aria-hidden="true" className="driver-paused__icon" />
      <div className="driver-paused__text">
        <span className="driver-paused__title">Live updates paused — retrying…</span>
        <span className="driver-paused__sub">
          {lastUpdated ? `Showing the last update from ${shortAgo(lastUpdated, now)}. ` : ""}
          Check the connection; we&apos;ll keep trying.
        </span>
      </div>
      <button
        type="button"
        className="driver-paused__btn"
        disabled={retrying}
        onClick={async () => {
          setRetrying(true);
          try {
            await onRetry();
          } finally {
            setRetrying(false);
          }
        }}
      >
        {retrying ? "Retrying…" : "Retry now"}
      </button>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Inline error                                                        */
/* ------------------------------------------------------------------ */

export function InlineError({ message }: { message: string | null | undefined }) {
  if (!message) return null;
  return (
    <div className="driver-error" role="alert">
      <CircleAlert size={16} aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Confirm sheet                                                       */
/* ------------------------------------------------------------------ */

export type ConfirmVariant = "primary" | "danger" | "amber";

export function ConfirmSheet({
  open,
  title,
  children,
  confirmLabel,
  confirmIcon,
  variant = "danger",
  cancelLabel = "Cancel",
  loading = false,
  error,
  onConfirm,
  onClose,
}: {
  open: boolean;
  title: string;
  children: ReactNode;
  confirmLabel: string;
  confirmIcon?: ReactNode;
  variant?: ConfirmVariant;
  cancelLabel?: string;
  loading?: boolean;
  error?: string | null;
  onConfirm: () => void;
  onClose: () => void;
}) {
  return (
    <Sheet
      open={open}
      onClose={() => {
        if (!loading) onClose();
      }}
      title={title}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={loading}>
            {cancelLabel}
          </Button>
          <Button variant={variant} onClick={onConfirm} loading={loading} icon={confirmIcon}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      <div className="driver-sheet">
        {children}
        <InlineError message={error ?? null} />
      </div>
    </Sheet>
  );
}

/* ------------------------------------------------------------------ */
/* Incident metadata                                                   */
/* ------------------------------------------------------------------ */

export type IncidentKind = "delay" | "breakdown" | "accident" | "diversion";

export interface IncidentMeta {
  label: string;
  /** Sheet title, e.g. "Report a breakdown" */
  sheetTitle: string;
  /** Tiny hint on the option tile */
  hint: string;
  /** breakdown / accident / diversion pause the bus on the map */
  suspends: boolean;
  Icon: LucideIcon;
  /** Prefilled message the driver can send as-is or edit (3–240 chars). */
  suggestedMessage: string;
}

export const INCIDENT_ORDER: IncidentKind[] = ["delay", "breakdown", "accident", "diversion"];

export const INCIDENT_META: Record<IncidentKind, IncidentMeta> = {
  delay: {
    label: "Delay",
    sheetTitle: "Report a delay",
    hint: "Bus keeps moving",
    suspends: false,
    Icon: Clock,
    suggestedMessage:
      "This bus is running late because of traffic. Please wait for the next bus or check the app for updates.",
  },
  breakdown: {
    label: "Breakdown",
    sheetTitle: "Report a breakdown",
    hint: "Pauses the bus",
    suspends: true,
    Icon: Wrench,
    suggestedMessage: "This bus has broken down. Please wait for the next bus or check the app for updates.",
  },
  accident: {
    label: "Accident",
    sheetTitle: "Report an accident",
    hint: "Pauses the bus",
    suspends: true,
    Icon: TriangleAlert,
    suggestedMessage:
      "This bus has been in an accident and has stopped. Please wait for the next bus or check the app for updates.",
  },
  diversion: {
    label: "Diversion",
    sheetTitle: "Report a diversion",
    hint: "Pauses the bus",
    suspends: true,
    Icon: RouteIcon,
    suggestedMessage:
      "This bus is on a diversion and may skip some stops. Please check the app for updates or ask the driver.",
  },
};

/* ------------------------------------------------------------------ */
/* Active alert row (driver console variant, dark)                     */
/* ------------------------------------------------------------------ */

const ALERT_ICONS: Record<AlertType, ReactNode> = {
  breakdown: <Wrench size={15} aria-hidden="true" />,
  accident: <TriangleAlert size={15} aria-hidden="true" />,
  delay: <Clock size={15} aria-hidden="true" />,
  diversion: <RouteIcon size={15} aria-hidden="true" />,
  info: <Info size={15} aria-hidden="true" />,
};

export function DriverAlertRow({ alert, tripId }: { alert: ServiceAlert; tripId: string }) {
  const now = useNow(30000);
  const level = alert.severity === "critical" ? "critical" : alert.severity === "info" ? "info" : "warning";
  const source = alert.source === "driver" ? "Driver report" : alert.source === "operator" ? "Operator update" : "System alert";
  return (
    <article className={`driver-alert driver-alert--${level}`} aria-label={`Active alert: ${alert.title}`}>
      <span className="driver-alert__icon" aria-hidden="true">
        {ALERT_ICONS[alert.type] ?? ALERT_ICONS.info}
      </span>
      <div className="grow">
        <div className="driver-alert__title">{alert.title}</div>
        <p className="driver-alert__msg">{alert.message}</p>
        <div className="driver-alert__meta">
          <span>{alert.trip_id === tripId ? "This trip" : alert.route_code ? `${alert.route_code} route` : "This route"}</span>
          <span aria-hidden="true">·</span>
          <span>{source}</span>
          <span aria-hidden="true">·</span>
          <span>{formatRelative(alert.created_at, now)}</span>
        </div>
      </div>
    </article>
  );
}
