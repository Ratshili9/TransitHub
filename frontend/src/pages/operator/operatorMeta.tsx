/**
 * Operator dashboard shared metadata + tiny pure helpers (v0.2 — Limpopo launch).
 * Presentation-only; data shapes come from lib/types v0.2. No hardcoded operators —
 * the signed-in company comes from the operator session / overview payload.
 */
import type { ReactNode } from "react";
import {
  Bus,
  Clock,
  Flag,
  Info,
  MapPin,
  Megaphone,
  MessageSquare,
  Route as RouteIcon,
  Ticket,
  TriangleAlert,
  UserCheck,
  Wallet,
  Wrench,
} from "lucide-react";
import type {
  AlertSeverity,
  AlertType,
  Crowding,
  DriverStatus,
  Operator,
  OperatorActivity,
  OperatorRoutePerf,
  ReportCategory,
  ServiceAlert,
  TripStatus,
} from "../../lib/types";

/* ------------------------------------------------------------------ */
/* Views                                                               */
/* ------------------------------------------------------------------ */
export type OpView = "overview" | "fleet" | "routes" | "drivers" | "reports" | "alerts";
export type AlertTone = "red" | "amber" | "blue";
export type ReportTone = "red" | "amber" | "blue" | "neutral";

export function isOpView(value: string | null): value is OpView {
  return (
    value === "overview" ||
    value === "fleet" ||
    value === "routes" ||
    value === "drivers" ||
    value === "reports" ||
    value === "alerts"
  );
}

export const VIEW_COPY: Record<Exclude<OpView, "overview">, { title: string; subtitle: string }> = {
  fleet: {
    title: "Fleet",
    subtitle: "Every bus on the road right now — next stop, estimated load and crowding at a glance.",
  },
  routes: {
    title: "Routes",
    subtitle: "How each route is performing today — boardings, fare value and on-time running.",
  },
  drivers: {
    title: "Drivers",
    subtitle: "Manage your driver team, assign them to buses and keep their sign-in codes secure.",
  },
  reports: {
    title: "Rider reports",
    subtitle: "Concerns raised by riders on your buses — review them, resolve them and keep a record.",
  },
  alerts: {
    title: "Service alerts",
    subtitle: "Publish updates to passengers and resolve alerts raised by operators and drivers.",
  },
};

export const OVERVIEW_SUBTITLE = "Here's how your network is moving today — every figure refreshed live from the demo sim.";

/* ------------------------------------------------------------------ */
/* Operators (all fields come from the session/overview at runtime)    */
/* ------------------------------------------------------------------ */
export function initialOf(name: string): string {
  return (name.trim().charAt(0) || "T").toUpperCase();
}

/** "Tebogo Mokoena" → "TM" (two initials, falls back to one). */
export function initialsOf(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0].charAt(0)}${parts[parts.length - 1].charAt(0)}`.toUpperCase();
}

export function operatorKindLabel(kind: Operator["kind"]): string {
  if (kind === "local") return "Local bus network";
  if (kind === "long_distance") return "Long-distance coach network";
  return "Mixed network";
}

export function operatorKindShort(kind: Operator["kind"]): string {
  if (kind === "local") return "Local city bus";
  if (kind === "long_distance") return "Long-distance coach";
  return "Mixed network";
}

export function routeKindLabel(kind: string): string {
  return kind === "long_distance" ? "Long-distance coach" : "Local bus";
}

/* ------------------------------------------------------------------ */
/* Date / greeting (always Africa/Johannesburg / SAST)                 */
/* ------------------------------------------------------------------ */
const SAST = "Africa/Johannesburg";

export function sastHour(ms: number): number {
  try {
    const parts = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", hour12: false, timeZone: SAST }).formatToParts(
      new Date(ms)
    );
    const value = Number(parts.find((p) => p.type === "hour")?.value ?? "0");
    return Number.isFinite(value) ? value % 24 : new Date(ms).getHours();
  } catch {
    return new Date(ms).getHours();
  }
}

export function greetingFor(ms: number): string {
  const hour = sastHour(ms);
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export function sastDateLabel(ms: number): string {
  try {
    return new Intl.DateTimeFormat("en-ZA", {
      weekday: "short",
      day: "numeric",
      month: "long",
      timeZone: SAST,
    }).format(new Date(ms));
  } catch {
    return new Date(ms).toLocaleDateString();
  }
}

/** "Updated 2s ago" / "Updated 3m ago" — used with useNow(1000) in the top bar. */
export function updatedLabel(lastUpdated: number | null, now: number): string {
  if (!lastUpdated) return "Connecting…";
  const seconds = Math.max(0, Math.floor((now - lastUpdated) / 1000));
  if (seconds <= 1) return "Updated just now";
  if (seconds < 60) return `Updated ${seconds}s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `Updated ${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  return `Updated ${hours}h ago`;
}

/* ------------------------------------------------------------------ */
/* Alerts                                                              */
/* ------------------------------------------------------------------ */
export const ALERT_TYPES: AlertType[] = ["delay", "diversion", "info", "breakdown", "accident"];

export interface AlertTypeMeta {
  label: string;
  /** how the API derives severity from the type */
  severity: AlertSeverity;
  tone: AlertTone;
  icon: ReactNode;
}

export function alertTypeMeta(type: AlertType): AlertTypeMeta {
  switch (type) {
    case "delay":
      return { label: "Delay", severity: "warning", tone: "amber", icon: <Clock size={16} aria-hidden="true" /> };
    case "diversion":
      return { label: "Diversion", severity: "warning", tone: "amber", icon: <RouteIcon size={16} aria-hidden="true" /> };
    case "breakdown":
      return { label: "Breakdown", severity: "critical", tone: "red", icon: <Wrench size={16} aria-hidden="true" /> };
    case "accident":
      return { label: "Accident", severity: "critical", tone: "red", icon: <TriangleAlert size={16} aria-hidden="true" /> };
    case "info":
    default:
      return { label: "Info", severity: "info", tone: "blue", icon: <Info size={16} aria-hidden="true" /> };
  }
}

export function severityMeta(severity: AlertSeverity): { label: string; tone: AlertTone } {
  if (severity === "critical") return { label: "Critical", tone: "red" };
  if (severity === "warning") return { label: "Warning", tone: "amber" };
  return { label: "Info", tone: "blue" };
}

export function sourceLabel(source: ServiceAlert["source"]): string {
  if (source === "driver") return "Driver report";
  if (source === "system") return "System notice";
  return "Operator update";
}

export function routeColorFor(
  routeId: string | null,
  routes: Pick<OperatorRoutePerf, "route_id" | "color">[]
): string | null {
  if (!routeId) return null;
  return routes.find((route) => route.route_id === routeId)?.color ?? null;
}

/* ------------------------------------------------------------------ */
/* Fleet / status helpers                                              */
/* ------------------------------------------------------------------ */
export function statusMeta(status: TripStatus): {
  label: string;
  tone: "green" | "red" | "amber" | "neutral";
  live: boolean;
} {
  switch (status) {
    case "running":
      return { label: "Running", tone: "green", live: true };
    case "suspended":
      return { label: "Suspended", tone: "red", live: false };
    case "scheduled":
      return { label: "Scheduled", tone: "neutral", live: false };
    case "completed":
    default:
      return { label: "Completed", tone: "neutral", live: false };
  }
}

export function driverStatusMeta(status: DriverStatus): { label: string; tone: "green" | "neutral" } {
  return status === "active" ? { label: "Active", tone: "green" } : { label: "Inactive", tone: "neutral" };
}

/** Load bar tone follows the same honest drivers as CrowdingPill: full → red, standing → amber. */
export function loadTone(crowding: Crowding, occupancyPercent: number): "green" | "amber" | "red" {
  if (crowding === "full") return "red";
  if (crowding === "standing") return "amber";
  if (occupancyPercent >= 100) return "red";
  return "green";
}

export function onTimeTone(percent: number): "good" | "warn" | "bad" {
  if (percent >= 90) return "good";
  if (percent >= 85) return "warn";
  return "bad";
}

export function totalOnBoard(fleet: { onboard: number }[]): number {
  return fleet.reduce((sum, row) => sum + row.onboard, 0);
}

export function averageLoad(fleet: { occupancy_percent: number }[]): number {
  if (fleet.length === 0) return 0;
  return Math.round(fleet.reduce((sum, row) => sum + row.occupancy_percent, 0) / fleet.length);
}

/* ------------------------------------------------------------------ */
/* Rider reports                                                       */
/* ------------------------------------------------------------------ */
export function reportCategoryMeta(category: ReportCategory): {
  label: string;
  tone: ReportTone;
  icon: ReactNode;
} {
  switch (category) {
    case "reckless_driving":
      return { label: "Reckless driving", tone: "red", icon: <TriangleAlert size={17} aria-hidden="true" /> };
    case "rude_behaviour":
      return { label: "Rude behaviour", tone: "amber", icon: <MessageSquare size={17} aria-hidden="true" /> };
    case "unsafe_vehicle":
      return { label: "Unsafe vehicle", tone: "red", icon: <Wrench size={17} aria-hidden="true" /> };
    case "missed_stop":
      return { label: "Missed my stop", tone: "blue", icon: <MapPin size={17} aria-hidden="true" /> };
    case "other":
    default:
      return { label: "Other concern", tone: "neutral", icon: <Flag size={17} aria-hidden="true" /> };
  }
}

export const REPORT_CATEGORIES: ReportCategory[] = [
  "reckless_driving",
  "rude_behaviour",
  "unsafe_vehicle",
  "missed_stop",
  "other",
];

/* ------------------------------------------------------------------ */
/* Activity feed                                                       */
/* ------------------------------------------------------------------ */
export function activityMeta(kind: OperatorActivity["kind"]): {
  icon: ReactNode;
  tone: "brand" | "blue" | "amber";
  label: string;
} {
  switch (kind) {
    case "pass":
      return { icon: <Ticket size={15} aria-hidden="true" />, tone: "brand", label: "Pass sale" };
    case "topup":
      return { icon: <Wallet size={15} aria-hidden="true" />, tone: "blue", label: "Demo top-up" };
    case "alert":
      return { icon: <Megaphone size={15} aria-hidden="true" />, tone: "amber", label: "Service alert" };
    case "board":
    default:
      return { icon: <UserCheck size={15} aria-hidden="true" />, tone: "brand", label: "Boarding" };
  }
}

/** Small fallback icon for a bus cell (kept here so icon imports stay in one place). */
export const busIcon = <Bus size={16} aria-hidden="true" />;
