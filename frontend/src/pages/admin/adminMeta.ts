/**
 * Platform owner console — view metadata, labels and small pure helpers.
 * Nothing here touches the API; see AdminWorkspace for data + mutations.
 */
import type { BadgeTone } from "../../components/ui";
import { formatDateShort, formatNumber, formatTime } from "../../lib/format";
import type {
  Ad,
  AdminOperatorSummary,
  Region,
  RegionStatus,
  Report,
  ReportCategory,
} from "../../lib/types";

export type AdminView = "overview" | "operators" | "ads" | "regions" | "reports";
export type ToastTone = "success" | "error";

export const ADMIN_VIEW_ORDER: AdminView[] = ["overview", "operators", "ads", "regions", "reports"];

export function isAdminView(value: string | null): value is AdminView {
  return value === "overview" || value === "operators" || value === "ads" || value === "regions" || value === "reports";
}

export const VIEW_COPY: Record<AdminView, { title: string; subtitle: string; docTitle: string }> = {
  overview: {
    title: "Overview",
    subtitle: "The whole network at a glance — operators, riders, reports and rollout.",
    docTitle: "Overview · Platform owner",
  },
  operators: {
    title: "Operators",
    subtitle: "Onboard bus companies, share access codes and control who can sign in.",
    docTitle: "Operators · Platform owner",
  },
  ads: {
    title: "Ads",
    subtitle: "Sponsored cards on passenger Home — create, pause and measure.",
    docTitle: "Ads · Platform owner",
  },
  regions: {
    title: "Regions",
    subtitle: "Control where TransitHub is live and which operators riders can see.",
    docTitle: "Regions · Platform owner",
  },
  reports: {
    title: "Reports",
    subtitle: "Rider concerns across every operator, in one place.",
    docTitle: "Reports · Platform owner",
  },
};

/* ------------------------------------------------------------------ */
/* Dates                                                               */
/* ------------------------------------------------------------------ */
const SAST = "Africa/Johannesburg";

const dateFmt = new Intl.DateTimeFormat("en-ZA", {
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: SAST,
});

/** e.g. "Thu, 17 Dec 2026" in South African time. */
export function sastDateLabel(now: number): string {
  return dateFmt.format(new Date(now));
}

/** "Updated 2s ago" / "Updated just now" / "Updated 3 min ago". */
export function updatedLabel(lastUpdated: number | null, now: number): string {
  if (!lastUpdated) return "Waiting for first update";
  const secs = Math.max(0, Math.floor((now - lastUpdated) / 1000));
  if (secs <= 2) return "Updated just now";
  if (secs < 60) return `Updated ${secs}s ago`;
  const mins = Math.floor(secs / 60);
  if (mins < 60) return `Updated ${mins} min ago`;
  const hrs = Math.floor(mins / 60);
  return `Updated ${hrs} hr${hrs === 1 ? "" : "s"} ago`;
}

/** Compact SAST date + time for schedules: "17 Dec, 10:00". */
export function scheduleStamp(iso: string | null | undefined): string {
  if (!iso) return "";
  return `${formatDateShort(iso)}, ${formatTime(iso)}`;
}

/* ------------------------------------------------------------------ */
/* Operators                                                           */
/* ------------------------------------------------------------------ */
export type OperatorKind = AdminOperatorSummary["kind"];

export function kindLabel(kind: OperatorKind | string | null | undefined): string {
  if (kind === "long_distance") return "Long-distance coach";
  if (kind === "mixed") return "Mixed network";
  return "Local bus";
}

export interface OperatorStatusInfo {
  label: "Live" | "Suspended" | "Hidden";
  tone: BadgeTone;
  detail: string;
  /** Longer explanation used in the operators list where there is room. */
  note: string;
}

export function operatorStatusInfo(
  op: Pick<AdminOperatorSummary, "status" | "live" | "province">
): OperatorStatusInfo {
  if (op.status === "suspended") {
    return {
      label: "Suspended",
      tone: "red",
      detail: "Suspended — hidden from riders and sign-in is blocked",
      note: "Suspended",
    };
  }
  if (op.live) {
    return { label: "Live", tone: "green", detail: "Live — visible to riders", note: "Live to riders" };
  }
  return {
    label: "Hidden",
    tone: "neutral",
    detail: `${op.province} is coming soon — this operator is hidden from riders`,
    note: "Hidden until the province is live",
  };
}

export interface OperatorSummaryCounts {
  total: number;
  active: number;
  suspended: number;
  live: number;
  hiddenActive: number;
}

export function operatorSummaryCounts(operators: AdminOperatorSummary[]): OperatorSummaryCounts {
  const active = operators.filter((op) => op.status === "active");
  return {
    total: operators.length,
    active: active.length,
    suspended: operators.length - active.length,
    live: active.filter((op) => op.live).length,
    hiddenActive: active.filter((op) => !op.live).length,
  };
}

export function initialsOf(name: string): string {
  const words = name
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (words.length === 0) return "TH";
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return `${words[0][0]}${words[1][0]}`.toUpperCase();
}

export const DEFAULT_OPERATOR_COLOR = "#0E6B4F";

export interface ColorSwatch {
  name: string;
  value: string;
}

/** Operator brand-shape presets (brand colours come from data, never from CSS). */
export const OPERATOR_SWATCHES: ColorSwatch[] = [
  { name: "Emerald", value: "#0E6B4F" },
  { name: "Violet", value: "#4B3FC2" },
  { name: "Amber", value: "#B45309" },
  { name: "Ocean blue", value: "#2F6FA8" },
  { name: "Teal", value: "#0F766E" },
  { name: "Rust", value: "#B0463C" },
  { name: "Plum", value: "#7C3AED" },
  { name: "Ink", value: "#1F2937" },
];

/* ------------------------------------------------------------------ */
/* Regions                                                             */
/* ------------------------------------------------------------------ */
export interface RegionCounts {
  operators: number;
  activeOperators: number;
  routes: number;
}

export function regionCounts(regionName: string, operators: AdminOperatorSummary[]): RegionCounts {
  const inRegion = operators.filter((op) => op.province === regionName);
  return {
    operators: inRegion.length,
    activeOperators: inRegion.filter((op) => op.status === "active").length,
    routes: inRegion.reduce((sum, op) => sum + (Number(op.routes_count) || 0), 0),
  };
}

export function sortRegions(regions: Region[]): Region[] {
  return [...regions].sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));
}

export function regionStatusLabel(status: RegionStatus): string {
  return status === "live" ? "Live now" : "Coming soon";
}

const LAUNCH_ORDER = ["Gauteng", "Western Cape", "KwaZulu-Natal", "Eastern Cape", "Free State", "Mpumalanga", "North West", "Northern Cape"];

/** Next provinces in the launch plan after the live ones, for rollout copy. */
export function nextRegions(regions: Region[], limit = 3): Region[] {
  const soon = regions.filter((r) => r.status !== "live");
  return soon
    .sort((a, b) => {
      const ai = LAUNCH_ORDER.indexOf(a.name);
      const bi = LAUNCH_ORDER.indexOf(b.name);
      return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi) || (a.sort_order ?? 0) - (b.sort_order ?? 0);
    })
    .slice(0, limit);
}

/* ------------------------------------------------------------------ */
/* Ads                                                                 */
/* ------------------------------------------------------------------ */
export type AdDisplayKey = "active" | "paused" | "scheduled" | "ended";

export interface AdStatusInfo {
  key: AdDisplayKey;
  label: string;
  tone: BadgeTone;
  detail: string;
}

/** What riders actually experience, derived from status + schedule. */
export function adStatusInfo(ad: Ad, now: number): AdStatusInfo {
  const starts = ad.starts_at ? Date.parse(ad.starts_at) : null;
  const ends = ad.ends_at ? Date.parse(ad.ends_at) : null;
  const hasStarts = starts !== null && !Number.isNaN(starts);
  const hasEnds = ends !== null && !Number.isNaN(ends);
  if (hasEnds && (ends as number) <= now) {
    return { key: "ended", label: "Ended", tone: "neutral", detail: "End date has passed — not shown to riders." };
  }
  if (ad.status === "paused") {
    return { key: "paused", label: "Paused", tone: "amber", detail: "Paused by the owner — not shown to riders." };
  }
  if (hasStarts && (starts as number) > now) {
    return { key: "scheduled", label: "Scheduled", tone: "blue", detail: "Starts later — not shown to riders yet." };
  }
  return { key: "active", label: "Active", tone: "green", detail: "Live in Sponsored on passenger Home." };
}

export function adScheduleLabel(ad: Pick<Ad, "starts_at" | "ends_at">): string {
  const { starts_at, ends_at } = ad;
  if (!starts_at && !ends_at) return "Always on";
  if (starts_at && ends_at) return `${scheduleStamp(starts_at)} → ${scheduleStamp(ends_at)}`;
  if (starts_at) return `From ${scheduleStamp(starts_at)}`;
  return `Until ${scheduleStamp(ends_at)}`;
}

export interface AdSummaryCounts {
  total: number;
  active: number;
  paused: number;
  scheduled: number;
  ended: number;
  clicks: number;
}

export function adSummaryCounts(ads: Ad[], now: number): AdSummaryCounts {
  const counts: AdSummaryCounts = { total: ads.length, active: 0, paused: 0, scheduled: 0, ended: 0, clicks: 0 };
  for (const ad of ads) {
    const { key } = adStatusInfo(ad, now);
    counts[key] += 1;
    counts.clicks += Number(ad.click_count) || 0;
  }
  return counts;
}

/* ------------------------------------------------------------------ */
/* Reports                                                             */
/* ------------------------------------------------------------------ */
export const REPORT_CATEGORIES: Record<ReportCategory, { label: string; tone: BadgeTone }> = {
  reckless_driving: { label: "Reckless driving", tone: "amber" },
  rude_behaviour: { label: "Rude behaviour", tone: "violet" },
  unsafe_vehicle: { label: "Unsafe vehicle", tone: "blue" },
  missed_stop: { label: "Missed my stop", tone: "neutral" },
  other: { label: "Other", tone: "neutral" },
};

export function reportCategoryInfo(category: ReportCategory | string | null | undefined): { label: string; tone: BadgeTone } {
  if (category && category in REPORT_CATEGORIES) return REPORT_CATEGORIES[category as ReportCategory];
  return { label: "Other", tone: "neutral" };
}

export type ReportFilter = "open" | "resolved" | "all";

export function filterReports(reports: Report[], filter: ReportFilter): Report[] {
  if (filter === "all") return reports;
  return reports.filter((report) => report.status === filter);
}

export function reportCountsLabel(n: number): string {
  return formatNumber(n);
}

/* ------------------------------------------------------------------ */
/* Misc                                                                */
/* ------------------------------------------------------------------ */
export function currentYear(): number {
  return new Date().getFullYear();
}

export function countLabel(n: number, singular: string, pluralForm?: string): string {
  return `${formatNumber(n)} ${n === 1 ? singular : pluralForm || `${singular}s`}`;
}
