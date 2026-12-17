import type { Crowding, PassStatus } from "./types";

export type Tone = "neutral" | "green" | "amber" | "red" | "blue" | "violet" | "dark";

const nf = new Intl.NumberFormat("en-ZA");

export function formatNumber(n: number): string {
  return nf.format(Math.round(n));
}

/** "15 credits" / "1 credit" */
export function formatCredits(n: number): string {
  return `${formatNumber(n)} ${Math.abs(n) === 1 ? "credit" : "credits"}`;
}

/** "≈ R15" — 1 credit = R1 in the pilot demo. */
export function formatRand(n: number): string {
  return `≈ R${formatNumber(n)}`;
}

export function formatTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return new Intl.DateTimeFormat("en-ZA", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "Africa/Johannesburg",
  }).format(d);
}

export function formatDateShort(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return new Intl.DateTimeFormat("en-ZA", { day: "numeric", month: "short", timeZone: "Africa/Johannesburg" }).format(d);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return `${formatDateShort(iso)}, ${formatTime(iso)}`;
}

/** "just now", "4 min ago", "2 hr ago" */
export function formatRelative(iso: string | null | undefined, now: number = Date.now()): string {
  if (!iso) return "";
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return "";
  const diff = Math.max(0, now - t);
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs} hr ago`;
  const days = Math.floor(hrs / 24);
  return `${days} day${days === 1 ? "" : "s"} ago`;
}

/** 54 → "54 min"; 375 → "6 hr 15 min" */
export function formatDuration(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined) return "—";
  if (minutes < 60) return `${Math.round(minutes)} min`;
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return m ? `${h} hr ${m} min` : `${h} hr`;
}

/** ETA label for the next bus: "Due", "3 min", "1 hr 5 min" */
export function formatEta(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined) return "—";
  if (minutes <= 0) return "Due";
  if (minutes < 60) return `${Math.round(minutes)} min`;
  return formatDuration(minutes);
}

export interface CrowdingInfo {
  label: string;
  tone: Tone;
  /** short explanation for first-timers */
  detail: string;
}

/**
 * Honest crowding wording: driver-reported category + estimated load.
 * "Almost full" when standing is allowed and the estimate is >= 80% of seats.
 * This is an estimate (app passes + walk-ups counted by the driver), not a sensor.
 */
export function crowdingInfo(crowding: Crowding | null | undefined, occupancyPercent?: number | null): CrowdingInfo {
  if (!crowding) {
    return { label: "Load unknown", tone: "neutral", detail: "The driver hasn't reported how full this bus is yet." };
  }
  if (crowding === "full") {
    return { label: "Full", tone: "red", detail: "This bus is full right now. You may need to wait for the next one." };
  }
  if (crowding === "standing") {
    if (typeof occupancyPercent === "number" && occupancyPercent >= 80) {
      return {
        label: "Almost full",
        tone: "amber",
        detail: "Standing is allowed on this bus, but seats are nearly gone.",
      };
    }
    return { label: "Standing only", tone: "amber", detail: "Seats are taken. Standing is allowed if you're in a hurry." };
  }
  return { label: "Seats available", tone: "green", detail: "There should be a seat for you on this bus." };
}

export function passStatusInfo(status: PassStatus): { label: string; tone: Tone } {
  switch (status) {
    case "active":
      return { label: "Ready to board", tone: "green" };
    case "boarded":
      return { label: "On board", tone: "blue" };
    case "completed":
      return { label: "Completed", tone: "neutral" };
    case "cancelled":
      return { label: "Cancelled", tone: "neutral" };
    case "expired":
      return { label: "Expired", tone: "amber" };
    default:
      return { label: status, tone: "neutral" };
  }
}

export function plural(n: number, singular: string, pluralForm?: string): string {
  return `${n} ${n === 1 ? singular : pluralForm || `${singular}s`}`;
}

/** "2 passengers · You + 1 friend" */
export function passengerBreakdown(n: number): string {
  if (n <= 1) return "Just you";
  return `You + ${n - 1} ${n - 1 === 1 ? "friend" : "friends"}`;
}

export function routeKindLabel(kind: string): string {
  return kind === "long_distance" ? "Long-distance coach" : "Local bus";
}

export function timeAgoShort(iso: string | null | undefined): string {
  return formatRelative(iso);
}
