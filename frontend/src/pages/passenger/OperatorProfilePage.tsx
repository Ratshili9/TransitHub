import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import type { CSSProperties, ReactNode } from "react";
import {
  ArrowRight,
  BadgeCheck,
  Bus,
  BusFront,
  ChevronRight,
  Clock,
  Flag,
  Info,
  Map as MapIcon,
  MapPin,
  Route as RouteIcon,
  ShieldCheck,
  Sparkles,
  Star,
  UserRound,
  Users,
} from "lucide-react";
import {
  BackButton,
  Badge,
  CrowdingPill,
  ErrorState,
  LiveDot,
  RouteBadge,
  Skeleton,
} from "../../components/ui";
import ReportSheet from "../../components/ReportSheet";
import { ApiError, api } from "../../lib/api";
import { formatCredits, formatEta, formatRand } from "../../lib/format";
import { useDocumentTitle, usePolling } from "../../lib/hooks";
import type { DriverPublic, Operator, OperatorProfile, RouteSummary } from "../../lib/types";
import "./OperatorProfilePage.css";

/* ------------------------------------------------------------------ */
/* Helpers                                                             */
/* ------------------------------------------------------------------ */
function initials(name: string): string {
  const parts = String(name ?? "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (parts.length === 0) return "?";
  return parts
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("");
}

function kindLabel(kind: Operator["kind"] | undefined): string {
  if (kind === "long_distance") return "Long-distance coach";
  if (kind === "mixed") return "Local & long-distance";
  return "Local bus";
}

function kindIcon(kind: Operator["kind"] | undefined): ReactNode {
  return kind === "long_distance" ? <BusFront size={12} aria-hidden="true" /> : <Bus size={12} aria-hidden="true" />;
}

function kindTone(kind: Operator["kind"] | undefined): "green" | "violet" {
  return kind === "long_distance" ? "violet" : "green";
}

function ratingText(value: number | null | undefined): string | null {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(1) : null;
}

/** Pick a readable foreground (near-white or dark ink) for an arbitrary operator brand colour. */
function readableOn(hex: string | null | undefined): string {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(hex ?? "").trim());
  if (!m) return "#ffffff";
  const n = parseInt(m[1], 16);
  const r = (n >> 16) & 255;
  const g = (n >> 8) & 255;
  const b = n & 255;
  const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  return luminance > 0.62 ? "#13231d" : "#ffffff";
}

function experienceLabel(years: number | null | undefined): string {
  const n = typeof years === "number" && Number.isFinite(years) ? Math.max(0, Math.round(years)) : 0;
  if (n === 0) return "New driver";
  return `${n} ${n === 1 ? "yr" : "yrs"} driving`;
}

function sortRoutes(list: RouteSummary[]): RouteSummary[] {
  return [...list].sort((a, b) => {
    const an = a.next_departure_minutes;
    const bn = b.next_departure_minutes;
    if (an === null && bn === null) return a.code.localeCompare(b.code);
    if (an === null) return 1;
    if (bn === null) return -1;
    if (an !== bn) return an - bn;
    return a.code.localeCompare(b.code);
  });
}

/* ------------------------------------------------------------------ */
/* States                                                              */
/* ------------------------------------------------------------------ */
function ProfileSkeleton() {
  return (
    <div className="page opp" aria-busy="true">
      <div className="opp-skel-hero" aria-hidden="true">
        <div className="row between">
          <Skeleton width={42} height={42} radius={99} />
          <Skeleton width={108} height={26} radius={99} />
        </div>
        <div className="row" style={{ gap: 12 }}>
          <Skeleton width={68} height={68} radius={20} />
          <div className="grow stack-sm">
            <Skeleton width="62%" height={28} />
            <Skeleton width="82%" height={15} />
          </div>
        </div>
        <Skeleton width="92%" height={14} />
        <Skeleton width="70%" height={14} />
      </div>
      <div className="opp-skel-stats" aria-hidden="true">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} width="100%" height={72} radius={16} />
        ))}
      </div>
      <div className="stack" aria-hidden="true">
        <Skeleton width={140} height={20} />
        <Skeleton width="100%" height={138} radius={22} />
        <Skeleton width="100%" height={138} radius={22} />
      </div>
      <span className="sr-only" role="status">
        Loading operator profile…
      </span>
    </div>
  );
}

function NotFound({ operatorId }: { operatorId: string }) {
  const shown = operatorId.length > 28 ? `${operatorId.slice(0, 28)}…` : operatorId;
  return (
    <div className="page opp opp--missing">
      <div className="opp-missing__head">
        <BackButton fallback="/routes" label="Go back" />
      </div>
      <div className="opp-missing__card">
        <div className="state">
          <div className="state__icon">
            <BusFront size={26} aria-hidden="true" />
          </div>
          <div className="state__title">This operator isn't on TransitHub right now.</div>
          <div className="state__desc">
            {shown
              ? `We couldn't find an operator called “${shown}” in your area. They may be paused or not live here yet — the routes that are running are still available.`
              : "The operator you're looking for may be paused or not live in your area yet. The routes that are running are still available."}
          </div>
          <div className="state__action opp-missing__actions">
            <Link to="/routes" className="btn btn--primary">
              <RouteIcon size={16} aria-hidden="true" /> Find a bus
            </Link>
            <Link to="/" className="btn btn--secondary">
              Back to home
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Route card                                                          */
/* ------------------------------------------------------------------ */
function ProfileRouteCard({ route }: { route: RouteSummary }) {
  const next = route.next_departure_minutes;
  const isLong = route.kind === "long_distance";
  return (
    <Link
      to={`/routes/${encodeURIComponent(route.id)}`}
      className="opp-route"
      style={{ "--route-color": route.color } as CSSProperties}
      aria-label={`${route.code} ${route.name}: ${
        next === null ? "no live bus right now" : `next bus ${formatEta(next)}`
      }, ${formatCredits(route.fare_credits)}. View route`}
    >
      <div className="opp-route__top">
        <RouteBadge code={route.code} color={route.color} />
        {isLong && (
          <Badge tone="violet" icon={<BusFront size={11} aria-hidden="true" />}>
            Long-distance
          </Badge>
        )}
        <span className={`opp-route__next ${next === null ? "is-none" : ""}`.trim()}>
          {next === null ? (
            "No live bus"
          ) : (
            <>
              Next <strong>{formatEta(next)}</strong>
            </>
          )}
        </span>
      </div>
      <div className="opp-route__name">{route.name}</div>
      <div className="opp-route__od">
        <span>{route.origin}</span>
        <ArrowRight size={12} aria-hidden="true" />
        <span>{route.destination}</span>
      </div>
      <div className="opp-route__foot">
        {route.crowding ? (
          <CrowdingPill crowding={route.crowding} />
        ) : (
          <span className="opp-route__none">Not running</span>
        )}
        <span className="opp-route__live">
          <LiveDot /> {route.live_buses} {route.live_buses === 1 ? "bus" : "buses"} live
        </span>
        <span className="opp-route__fare">
          <strong>{formatCredits(route.fare_credits)}</strong> <small>{formatRand(route.fare_credits)}</small>
        </span>
        <span className="opp-route__chev" aria-hidden="true">
          <ChevronRight size={17} />
        </span>
      </div>
    </Link>
  );
}

/* ------------------------------------------------------------------ */
/* Driver card                                                         */
/* ------------------------------------------------------------------ */
function DriverCard({ driver }: { driver: DriverPublic }) {
  const rating = ratingText(driver.rating);
  const languages = Array.isArray(driver.languages) ? driver.languages.filter(Boolean) : [];
  return (
    <article className="opp-driver">
      <div className="opp-driver__top">
        <span className="opp-driver__avatar" aria-hidden="true">
          {initials(driver.name)}
        </span>
        <div className="opp-driver__id">
          <h3 className="opp-driver__name">{driver.name || "Driver"}</h3>
          <div className="opp-driver__meta">
            <span>{experienceLabel(driver.experience_years)}</span>
            {languages.length > 0 && (
              <>
                <span aria-hidden="true">·</span>
                <span>{languages.join(" · ")}</span>
              </>
            )}
          </div>
        </div>
        {rating !== null && (
          <span className="opp-driver__rating" title="Demo rating — seeded demo data, not real reviews">
            <Star size={12} fill="currentColor" aria-hidden="true" /> {rating} <small>demo</small>
          </span>
        )}
      </div>
      {driver.bio && <p className="opp-driver__bio">{driver.bio}</p>}
    </article>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */
function OperatorProfileView({ operatorId }: { operatorId: string }) {
  const poll = usePolling<OperatorProfile>(() => api.getOperatorProfile(operatorId), 4000, !!operatorId);
  const profile = poll.data;
  const error = poll.error;
  const notFound =
    !operatorId || (error instanceof ApiError && (error.status === 404 || error.code === "OPERATOR_NOT_FOUND"));
  const [reportOpen, setReportOpen] = useState(false);

  const op = profile?.operator ?? null;
  useDocumentTitle(notFound ? "Operator not found" : op ? `${op.name} · Operator profile` : "Operator profile");

  const routes = useMemo<RouteSummary[]>(() => sortRoutes(profile?.routes ?? []), [profile]);
  const drivers = useMemo<DriverPublic[]>(() => {
    const list = Array.isArray(profile?.drivers) ? profile.drivers : [];
    return [...list].sort((a, b) => (b.experience_years ?? 0) - (a.experience_years ?? 0));
  }, [profile]);

  if (notFound) return <NotFound operatorId={operatorId} />;

  if (!profile || !op) {
    if (error) {
      return (
        <div className="page opp opp--missing">
          <div className="opp-missing__head">
            <BackButton fallback="/routes" label="Go back" />
          </div>
          <div className="opp-missing__card">
            <ErrorState
              title="We couldn't load this profile"
              message={error.message || "Check your connection and try again."}
              onRetry={() => void poll.refresh()}
            />
          </div>
        </div>
      );
    }
    return <ProfileSkeleton />;
  }

  const rating = ratingText(op.rating);
  const hasSince = typeof op.since === "number" && Number.isFinite(op.since) && op.since > 0;
  const rawStats = profile.stats;
  const stats = {
    routes: typeof rawStats?.routes === "number" ? rawStats.routes : routes.length,
    live_buses:
      typeof rawStats?.live_buses === "number"
        ? rawStats.live_buses
        : routes.reduce((sum, r) => sum + (r.live_buses ?? 0), 0),
    drivers: typeof rawStats?.drivers === "number" ? rawStats.drivers : drivers.length,
    passengers_today: typeof rawStats?.passengers_today === "number" ? rawStats.passengers_today : 0,
  };
  const kind = kindLabel(op.kind);
  const hasReport = typeof op.id === "string" && op.id.length > 0;
  const avatarFg = readableOn(op.color);

  return (
    <div
      className="page opp"
      style={{ "--op-color": op.color || "var(--brand)", "--op-fg": avatarFg } as CSSProperties}
    >
      {/* ---------- Hero ---------- */}
      <header className="opp-hero">
        <div className="opp-hero__bar">
          <BackButton fallback="/" label="Go back" />
          <span className="opp-hero__eyebrow">
            <BadgeCheck size={13} aria-hidden="true" /> Operator profile
          </span>
          <Link to="/map" className="opp-hero__maplink">
            <MapIcon size={14} aria-hidden="true" /> Live map
          </Link>
        </div>

        <div className="opp-hero__id">
          <span className="opp-hero__avatar" aria-hidden="true">
            {initials(op.name)}
          </span>
          <div className="opp-hero__titles">
            <h1 className="opp-hero__name">{op.name}</h1>
            {op.tagline && <p className="opp-hero__tagline">{op.tagline}</p>}
          </div>
        </div>

        <div className="opp-hero__meta">
          {rating !== null && (
            <span className="opp-hero__rating" title="Demo rating — seeded demo data, not real reviews">
              <Star size={13} fill="currentColor" aria-hidden="true" /> {rating} <small>Demo rating</small>
            </span>
          )}
          {hasSince && (
            <span className="opp-hero__meta-item">
              <Clock size={12} aria-hidden="true" /> Since {op.since}
            </span>
          )}
          {op.province && (
            <span className="opp-hero__meta-item">
              <MapPin size={12} aria-hidden="true" /> {op.province}
            </span>
          )}
        </div>

        <div className="opp-hero__chips">
          <Badge tone={kindTone(op.kind)} icon={kindIcon(op.kind)}>
            {kind}
          </Badge>
          <Badge tone="neutral" icon={<ShieldCheck size={12} aria-hidden="true" />}>
            TransitHub partner · demo data
          </Badge>
        </div>

        {op.description && <p className="opp-hero__desc">{op.description}</p>}

        {op.operating_area && (
          <p className="opp-hero__area">
            <MapPin size={12} aria-hidden="true" /> Serving {op.operating_area}
          </p>
        )}
      </header>

      {poll.error && (
        <div className="opp-warn" role="status">
          <Info size={14} aria-hidden="true" />
          <span className="grow">Live updates paused — showing the last update.</span>
          <button type="button" className="opp-warn__retry" onClick={() => void poll.refresh()}>
            Retry
          </button>
        </div>
      )}

      {/* ---------- Stats ---------- */}
      <section className="opp-stats" aria-label={`${op.name} at a glance`}>
        <div className="opp-stat">
          <span className="opp-stat__icon" aria-hidden="true">
            <RouteIcon size={15} />
          </span>
          <strong className="opp-stat__value">{stats.routes}</strong>
          <span className="opp-stat__label">Routes</span>
        </div>
        <div className="opp-stat">
          <span className="opp-stat__icon" aria-hidden="true">
            <Bus size={15} />
          </span>
          <strong className="opp-stat__value">{stats.live_buses}</strong>
          <span className="opp-stat__label">Live buses</span>
        </div>
        <div className="opp-stat">
          <span className="opp-stat__icon" aria-hidden="true">
            <Users size={15} />
          </span>
          <strong className="opp-stat__value">{stats.drivers}</strong>
          <span className="opp-stat__label">Drivers</span>
        </div>
        <div className="opp-stat">
          <span className="opp-stat__icon" aria-hidden="true">
            <UserRound size={15} />
          </span>
          <strong className="opp-stat__value">{stats.passengers_today}</strong>
          <span className="opp-stat__label">
            Riders today <em>(demo)</em>
          </span>
        </div>
      </section>

      {/* ---------- Routes ---------- */}
      <section className="opp-section" aria-labelledby="opp-routes-title">
        <div className="section-head">
          <div className="opp-section__head">
            <h2 id="opp-routes-title" className="section-title">
              Routes
            </h2>
            <span className="opp-section__count">{routes.length}</span>
          </div>
          <Link to="/routes" className="section-link">
            All routes <ChevronRight size={14} aria-hidden="true" />
          </Link>
        </div>

        {routes.length === 0 ? (
          <div className="opp-empty">
            <span className="opp-empty__icon" aria-hidden="true">
              <RouteIcon size={20} />
            </span>
            <div>
              <strong>No published routes right now</strong>
              <p>{op.name} isn't running any public routes at the moment. Check back soon or browse all routes.</p>
            </div>
          </div>
        ) : (
          <div className="opp-routes">
            {routes.map((r) => (
              <ProfileRouteCard key={r.id} route={r} />
            ))}
          </div>
        )}
      </section>

      {/* ---------- Drivers ---------- */}
      <section className="opp-section" aria-labelledby="opp-drivers-title">
        <div className="section-head">
          <div className="opp-section__head">
            <h2 id="opp-drivers-title" className="section-title">
              Drivers
            </h2>
            <span className="opp-section__count">{drivers.length}</span>
          </div>
        </div>

        {drivers.length === 0 ? (
          <div className="opp-empty">
            <span className="opp-empty__icon" aria-hidden="true">
              <Users size={20} />
            </span>
            <div>
              <strong>No drivers listed yet</strong>
              <p>Driver profiles for {op.name} will appear here once they're added to the team.</p>
            </div>
          </div>
        ) : (
          <div className="opp-drivers">
            {drivers.map((d) => (
              <DriverCard key={d.id || d.name} driver={d} />
            ))}
          </div>
        )}

        <div className="opp-note">
          <ShieldCheck size={15} aria-hidden="true" />
          <span>
            Driver profiles show only what riders need. <strong>No phone numbers or personal contact details are shared.</strong>
          </span>
        </div>
      </section>

      {/* ---------- Demo note ---------- */}
      <div className="opp-demo">
        <Info size={15} aria-hidden="true" />
        <span>
          <strong>Demo data:</strong> operator profiles, ratings and driver experience are demo data. Buses are simulated and
          operators are fictional.
        </span>
      </div>

      {/* ---------- CTA ---------- */}
      <section className="opp-cta" aria-labelledby="opp-cta-title">
        <div className="opp-cta__glow" aria-hidden="true" />
        <span className="opp-cta__eyebrow">
          <Sparkles size={13} aria-hidden="true" /> Ride with {op.name}
        </span>
        <h2 id="opp-cta-title" className="opp-cta__title">
          See where their buses are right now.
        </h2>
        <p className="opp-cta__text">Follow live buses on the map, check ETAs and find the stop nearest to you.</p>
        <div className="opp-cta__actions">
          <Link to="/map" className="btn btn--amber btn--lg opp-cta__primary">
            <MapIcon size={16} aria-hidden="true" /> Open live map
          </Link>
          <button
            type="button"
            className="btn btn--secondary btn--lg opp-cta__report"
            onClick={() => setReportOpen(true)}
            aria-haspopup="dialog"
          >
            <Flag size={15} aria-hidden="true" /> Report a concern
          </button>
        </div>
        <p className="opp-cta__fine">Reports go to {op.name} and the TransitHub team. Your name and number are never shared.</p>
      </section>

      <p className="opp-foot">
        Limpopo pilot v0.2 · Fictional operators · Simulated buses · Demo credits only
      </p>

      {/* ---------- Report a concern ---------- */}
      {hasReport && (
        <ReportSheet
          open={reportOpen}
          onClose={() => setReportOpen(false)}
          operatorId={op.id}
          contextLabel={op.name}
        />
      )}
    </div>
  );
}

export default function OperatorProfilePage() {
  const { operatorId } = useParams<{ operatorId: string }>();
  return <OperatorProfileView key={operatorId ?? "missing"} operatorId={operatorId ?? ""} />;
}
