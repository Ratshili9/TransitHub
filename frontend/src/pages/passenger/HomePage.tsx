import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import type { CSSProperties, ReactNode } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  Bell,
  Bus,
  BusFront,
  CarTaxiFront,
  ChevronRight,
  Coins,
  MapPin,
  MapPinned,
  Megaphone,
  Search,
  Sparkles,
  TrainFront,
  TriangleAlert,
  UserPlus,
  WifiOff,
} from "lucide-react";
import {
  AlertBanner,
  CrowdingPill,
  EmptyState,
  ErrorState,
  LiveDot,
  Logo,
  RouteBadge,
  Skeleton,
} from "../../components/ui";
import { api } from "../../lib/api";
import { formatCredits, formatEta, formatRand } from "../../lib/format";
import { useDocumentTitle, useLive, usePolling } from "../../lib/hooks";
import { useWallet } from "../../lib/wallet";
import type { Ad, LiveTrip, Operator, Region, RouteSummary } from "../../lib/types";
import "./HomePage.css";

interface OperatorCard {
  id: string;
  name: string;
  tagline?: string;
  color: string;
  area?: string;
  kind?: Operator["kind"];
}

const AD_TONES = ["green", "amber", "violet"] as const;

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "S";
  return parts
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("");
}

function adIsExternal(url: string): boolean {
  return /^https?:\/\//i.test(url.trim());
}

function adIsSafe(url: string): boolean {
  const u = url.trim();
  return adIsExternal(u) || u.startsWith("/");
}

function adWithinSchedule(ad: Ad, now: number): boolean {
  const start = ad.starts_at ? new Date(ad.starts_at).getTime() : null;
  const end = ad.ends_at ? new Date(ad.ends_at).getTime() : null;
  if (start !== null && Number.isFinite(start) && start > now) return false;
  if (end !== null && Number.isFinite(end) && end < now) return false;
  return true;
}

/** The next bus at the origin is the running trip closest to finishing its loop. */
function nearestOriginTrip(trips: LiveTrip[], routeId: string): LiveTrip | undefined {
  let best: LiveTrip | undefined;
  for (const t of trips) {
    if (t.route_id !== routeId || t.status !== "running") continue;
    if (!best || t.progress > best.progress) best = t;
  }
  return best;
}

function sortRoutes(list: RouteSummary[]): RouteSummary[] {
  return [...list].sort((a, b) => {
    const an = a.next_departure_minutes;
    const bn = b.next_departure_minutes;
    if (an === null && bn === null) return a.id.localeCompare(b.id);
    if (an === null) return 1;
    if (bn === null) return -1;
    if (an !== bn) return an - bn;
    return a.id.localeCompare(b.id);
  });
}

function LiveCardsSkeleton() {
  return (
    <div className="home-live-row" aria-hidden="true">
      {[0, 1].map((i) => (
        <div key={i} className="home-bus-card home-bus-card--skeleton">
          <div className="row between">
            <Skeleton width={52} height={26} radius={10} />
            <Skeleton width={72} height={14} />
          </div>
          <Skeleton width="72%" height={18} />
          <Skeleton width="88%" height={13} />
          <div className="home-skel-row">
            <Skeleton width={86} height={26} />
            <Skeleton width={62} height={22} radius={99} />
          </div>
          <div className="home-skel-row">
            <Skeleton width={96} height={22} radius={99} />
            <Skeleton width={70} height={14} />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function HomePage() {
  useDocumentTitle("Home");
  const navigate = useNavigate();
  const { wallet } = useWallet();
  const routesPoll = usePolling<RouteSummary[]>(async () => (await api.getRoutes()).routes, 2000);
  const livePoll = useLive(2000);
  const regionsPoll = usePolling<Region[]>(async () => (await api.getRegions()).regions ?? [], 20000);
  const adsPoll = usePolling<Ad[]>(async () => (await api.getAds()).ads ?? [], 15000);
  const routes = routesPoll.data;
  const live = livePoll.live;
  const trips = live?.trips ?? [];
  const liveAlerts = live?.alerts ?? [];
  const [operators, setOperators] = useState<Operator[]>([]);

  useEffect(() => {
    let alive = true;
    api
      .getOperators()
      .then((res) => {
        if (alive) setOperators(res.operators ?? []);
      })
      .catch(() => {
        /* the operator list falls back to what the routes response tells us */
      });
    return () => {
      alive = false;
    };
  }, []);

  const opCards = useMemo<OperatorCard[]>(() => {
    if (operators.length) {
      return operators.map((o) => ({
        id: o.id,
        name: o.name,
        tagline: o.tagline,
        color: o.color,
        area: o.operating_area,
        kind: o.kind,
      }));
    }
    const seen = new Map<string, OperatorCard>();
    for (const r of routes ?? []) {
      if (!seen.has(r.operator_id)) {
        seen.set(r.operator_id, {
          id: r.operator_id,
          name: r.operator_name,
          color: r.operator_color || r.color,
          kind: r.kind,
        });
      }
    }
    return [...seen.values()];
  }, [operators, routes]);

  const routeCount = (operatorId: string) => (routes ?? []).filter((r) => r.operator_id === operatorId).length;

  const latestAlert = liveAlerts[0] ?? null;
  const alertCount = liveAlerts.length;

  const liveRoutes = useMemo(() => sortRoutes(routes ?? []), [routes]);

  /* ---- Coverage ("Where we're live") ---- */
  const regions = regionsPoll.data ?? [];
  const liveRegions = regions.filter((r) => r.status === "live");
  const upcomingRegions = regions.filter((r) => r.status !== "live");
  const shownRegions = regions.slice(0, 4);
  const moreRegions = regions.slice(4);
  const liveNames = liveRegions.map((r) => r.name);
  const nextNames = upcomingRegions.slice(0, 2).map((r) => r.name);

  /* ---- Sponsored (demo ads) — hidden if none or if the fetch fails ---- */
  const ads = useMemo<Ad[]>(() => {
    const now = Date.now();
    return (adsPoll.data ?? [])
      .filter((a) => a.status === "active" && typeof a.cta_url === "string" && adIsSafe(a.cta_url))
      .filter((a) => adWithinSchedule(a, now))
      .slice(0, 3);
  }, [adsPoll.data]);

  const greetName =
    wallet?.display_name && wallet.display_name.trim() && wallet.display_name.trim().toLowerCase() !== "guest rider"
      ? wallet.display_name.trim()
      : "rider";

  const retry = () => {
    void routesPoll.refresh();
    void livePoll.refresh();
  };

  const trackAdClick = (ad: Ad) => {
    void api.clickAd(ad.id).catch(() => {
      /* click counting is best-effort and must never block the ad link */
    });
  };

  const adInner = (ad: Ad, external: boolean): ReactNode => (
    <>
      <div className="home-ad__top">
        <span className="home-ad__tag">
          <Megaphone size={11} aria-hidden="true" /> Sponsored · Demo sponsor
        </span>
        <span className="home-ad__advertiser">{ad.advertiser}</span>
      </div>
      <div className="home-ad__body">
        <span className="home-ad__mark" aria-hidden="true">
          {initials(ad.advertiser)}
        </span>
        <div className="home-ad__copy">
          <div className="home-ad__title">{ad.title}</div>
          <p className="home-ad__text">{ad.body}</p>
        </div>
      </div>
      <div className="home-ad__foot">
        <span className="home-ad__cta">
          {ad.cta_label} {external ? <ArrowUpRight size={13} aria-hidden="true" /> : <ArrowRight size={13} aria-hidden="true" />}
        </span>
        {external && <span className="home-ad__newtab">Opens in a new tab</span>}
      </div>
    </>
  );

  return (
    <div className="page home">
      {/* ---------- Header ---------- */}
      <header className="home-top">
        <Logo size={34} />
        <div className="home-top__actions">
          <Link
            to="/alerts"
            className="home-bell"
            aria-label={alertCount ? `Service alerts — ${alertCount} active` : "Service alerts"}
          >
            <Bell size={19} aria-hidden="true" />
            {alertCount > 0 && (
              <span className="home-bell__count" aria-hidden="true">
                {alertCount}
              </span>
            )}
          </Link>
          <Link
            to="/wallet"
            className="credits-pill home-credits"
            aria-label={wallet ? `Your wallet: ${formatCredits(wallet.credits)}. Open wallet` : "Open wallet"}
          >
            <span className="credits-pill__coin" aria-hidden="true">
              <Coins size={14} />
            </span>
            <span className="home-credits__num">{wallet ? wallet.credits : "—"}</span>
            <span className="home-credits__word">credits</span>
          </Link>
        </div>
      </header>

      {/* ---------- Greeting ---------- */}
      <section className="home-greet" aria-labelledby="home-greeting">
        <span className="home-loc">
          <MapPin size={12} aria-hidden="true" /> Polokwane, Limpopo
        </span>
        <h1 id="home-greeting" className="home-greet__hi">
          Molo, {greetName} <span aria-hidden="true">👋</span>
        </h1>
        <p className="home-greet__sub">Buses, made easy. Here's what's moving around Polokwane right now.</p>
      </section>

      {/* ---------- Transport chooser ---------- */}
      <section className="home-chooser" aria-label="Choose how you're travelling">
        <h2 className="sr-only">Choose your transport</h2>
        <button type="button" className="home-mode home-mode--active" aria-pressed="true">
          <span className="home-mode__icon" aria-hidden="true">
            <Bus size={19} />
          </span>
          <span className="home-mode__text">
            <strong>Bus</strong>
            <small>Live now</small>
          </span>
        </button>
        <button type="button" className="home-mode" disabled aria-label="Taxi — coming soon">
          <span className="home-mode__icon" aria-hidden="true">
            <CarTaxiFront size={19} />
          </span>
          <span className="home-mode__text">
            <strong>Taxi</strong>
            <small>Soon</small>
          </span>
        </button>
        <button type="button" className="home-mode" disabled aria-label="Train — coming soon">
          <span className="home-mode__icon" aria-hidden="true">
            <TrainFront size={19} />
          </span>
          <span className="home-mode__text">
            <strong>Train</strong>
            <small>Soon</small>
          </span>
        </button>
      </section>

      {/* ---------- Search CTA ---------- */}
      <Link to="/routes" className="home-search" aria-label="Where are you going? Find a bus route">
        <span className="home-search__icon" aria-hidden="true">
          <Search size={21} />
        </span>
        <span className="home-search__text">
          <strong>Where are you going?</strong>
          <small>Find a route, stop or operator</small>
        </span>
        <span className="home-search__go" aria-hidden="true">
          <ArrowRight size={18} />
        </span>
      </Link>

      {/* ---------- Latest alert strip ---------- */}
      {latestAlert && (
        <div className="home-alert">
          <AlertBanner compact alert={latestAlert} onClick={() => navigate("/alerts")} />
          {alertCount > 1 && (
            <Link to="/alerts" className="home-alert__more">
              +{alertCount - 1} more
            </Link>
          )}
        </div>
      )}

      {/* ---------- Live buses ---------- */}
      <section className="home-section" aria-labelledby="home-live-title">
        <div className="section-head">
          <div className="home-live-head">
            <h2 id="home-live-title" className="section-title">
              Buses near you
            </h2>
            <span className="home-live-chip">
              <LiveDot /> Live
            </span>
          </div>
          <Link to="/routes" className="section-link">
            All routes <ChevronRight size={14} aria-hidden="true" />
          </Link>
        </div>

        {!routes && routesPoll.error && (
          <div className="home-error-card">
            <ErrorState
              title="We can't load buses right now"
              message={routesPoll.error.message || "Check your connection and try again."}
              onRetry={retry}
            />
          </div>
        )}

        {!routes && !routesPoll.error && <LiveCardsSkeleton />}

        {routes && livePoll.error && (
          <div className="home-warn" role="status">
            <WifiOff size={14} aria-hidden="true" />
            <span className="grow">Live updates paused — showing the latest times.</span>
            <button type="button" className="home-warn__retry" onClick={() => void livePoll.refresh()}>
              Retry
            </button>
          </div>
        )}

        {routes && routes.length === 0 && (
          <EmptyState
            icon={<Bus size={24} />}
            title="No routes on the road yet"
            description="Bus operators haven't added routes to this demo yet. Check back soon."
          />
        )}

        {routes && routes.length > 0 && (
          <div className="home-live-row no-scrollbar" role="list" aria-label="Routes with live buses">
            {liveRoutes.map((r) => {
              const nearest = nearestOriginTrip(trips, r.id);
              const running = trips.filter((t) => t.route_id === r.id && t.status === "running").length;
              const busCount = live ? running : r.live_buses;
              const next = r.next_departure_minutes;
              const occupancy = nearest?.occupancy_percent;
              return (
                <div role="listitem" key={r.id} className="home-live-item">
                  <Link
                    to={`/routes/${r.id}`}
                    className="home-bus-card"
                    style={{ "--route-color": r.color } as CSSProperties}
                    aria-label={`${r.code} ${r.name}: ${
                      next === null ? "no bus running" : `next bus ${formatEta(next)}`
                    }, ${formatCredits(r.fare_credits)}. View route`}
                  >
                    <div className="home-bus-card__top">
                      <RouteBadge code={r.code} color={r.color} />
                      <span className="home-bus-card__op">{r.operator_name}</span>
                      {r.alert_count > 0 && (
                        <span
                          className="home-bus-card__alert"
                          title={`${r.alert_count} active service ${r.alert_count === 1 ? "alert" : "alerts"}`}
                        >
                          <TriangleAlert size={12} aria-hidden="true" />
                          {r.alert_count}
                          <span className="sr-only">
                            {" "}
                            active service {r.alert_count === 1 ? "alert" : "alerts"}
                          </span>
                        </span>
                      )}
                    </div>

                    <div className="home-bus-card__name">{r.name}</div>
                    <div className="home-bus-card__od">
                      <span>{r.origin}</span>
                      <ArrowRight size={11} aria-hidden="true" />
                      <span>{r.destination}</span>
                    </div>

                    <div className="home-bus-card__live">
                      <div className="home-bus-card__eta-wrap">
                        <span className="home-bus-card__label">Next bus</span>
                        {next === null ? (
                          <span className="home-bus-card__eta home-bus-card__eta--none">No live bus</span>
                        ) : (
                          <span className="home-bus-card__eta">{formatEta(next)}</span>
                        )}
                      </div>
                      <span className={`home-bus-card__count ${busCount === 0 ? "is-zero" : ""}`}>
                        <LiveDot /> {busCount} {busCount === 1 ? "bus" : "buses"}
                      </span>
                    </div>

                    <div className="home-bus-card__foot">
                      {r.crowding ? (
                        <CrowdingPill crowding={r.crowding} occupancyPercent={occupancy} />
                      ) : (
                        <span className="home-bus-card__none">Not running</span>
                      )}
                      <span className="home-bus-card__fare">
                        <strong>{formatCredits(r.fare_credits)}</strong> <small>{formatRand(r.fare_credits)}</small>
                      </span>
                    </div>
                  </Link>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* ---------- Sponsored (demo ads) ---------- */}
      {ads.length > 0 && (
        <section className="home-section home-ads" aria-labelledby="home-ads-title">
          <div className="section-head">
            <div className="home-live-head">
              <h2 id="home-ads-title" className="section-title">
                Sponsored
              </h2>
              <span className="home-ads__badge">
                <Megaphone size={11} aria-hidden="true" /> Demo sponsor
              </span>
            </div>
          </div>
          <div className="home-ads__list">
            {ads.map((ad, i) => {
              const external = adIsExternal(ad.cta_url);
              const tone = AD_TONES[i % AD_TONES.length];
              const cls = `home-ad home-ad--${tone}`;
              return external ? (
                <a
                  key={ad.id}
                  href={ad.cta_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={cls}
                  onClick={() => trackAdClick(ad)}
                >
                  {adInner(ad, true)}
                </a>
              ) : (
                <Link key={ad.id} to={ad.cta_url} className={cls} onClick={() => trackAdClick(ad)}>
                  {adInner(ad, false)}
                </Link>
              );
            })}
          </div>
          <p className="home-ads__fine">Sponsored messages from demo partners — they never change your routes or fares.</p>
        </section>
      )}

      {/* ---------- Where we're live ---------- */}
      {shownRegions.length > 0 && (
        <section className="home-section home-coverage" aria-labelledby="home-coverage-title">
          <div className="section-head">
            <h2 id="home-coverage-title" className="section-title">
              Where we're live
            </h2>
            <span className="home-coverage__count">
              {liveRegions.length} of {regions.length} {regions.length === 1 ? "province" : "provinces"} live
            </span>
          </div>
          <div className="home-coverage__card">
            <div className="home-coverage__lead">
              <span className="home-coverage__icon" aria-hidden="true">
                <MapPinned size={17} />
              </span>
              <p>
                {liveNames.length > 0 ? (
                  <>
                    TransitHub is live in <strong>{liveNames.join(", ")}</strong> first
                    {nextNames.length > 0 ? (
                      <>
                        {" "}
                        — <strong>{nextNames.join(", ")}</strong> and more are next.
                      </>
                    ) : (
                      "."
                    )}
                  </>
                ) : (
                  <>
                    TransitHub is rolling out across South Africa
                    {nextNames.length > 0 ? (
                      <>
                        {" "}
                        — <strong>{nextNames.join(", ")}</strong> are next.
                      </>
                    ) : (
                      "."
                    )}
                  </>
                )}
              </p>
            </div>
            <ul className="home-regions" aria-label="Provinces and rollout status">
              {shownRegions.map((r) => {
                const isLive = r.status === "live";
                return (
                  <li key={r.id} className={`home-region ${isLive ? "is-live" : ""}`.trim()}>
                    <span className="home-region__dot" aria-hidden="true">
                      {isLive ? <LiveDot /> : <MapPin size={11} />}
                    </span>
                    <span className="home-region__name">{r.name}</span>
                    <span className="home-region__status">{isLive ? "Live now" : "Coming soon"}</span>
                  </li>
                );
              })}
            </ul>
            {moreRegions.length > 0 && (
              <p className="home-coverage__more" title={moreRegions.map((r) => r.name).join(", ")}>
                + {moreRegions.length} more {moreRegions.length === 1 ? "province" : "provinces"} on the roadmap —{" "}
                {moreRegions.map((r) => r.name).join(", ")}
              </p>
            )}
          </div>
        </section>
      )}

      {/* ---------- Operators ---------- */}
      {opCards.length > 0 && (
        <section className="home-section" aria-labelledby="home-ops-title">
          <div className="section-head">
            <h2 id="home-ops-title" className="section-title">
              Operators on TransitHub
            </h2>
          </div>
          <div className="home-ops">
            {opCards.map((op) => (
              <div key={op.id} className="home-op" style={{ "--op-color": op.color } as CSSProperties}>
                <Link
                  to={`/routes?operator=${encodeURIComponent(op.id)}`}
                  className="home-op__main"
                  aria-label={`${op.name} routes${op.tagline ? ` — ${op.tagline}` : ""}`}
                >
                  <span className="home-op__mark" aria-hidden="true">
                    {op.kind === "long_distance" ? <BusFront size={20} /> : <Bus size={20} />}
                  </span>
                  <span className="home-op__body">
                    <span className="home-op__name">{op.name}</span>
                    {op.tagline && <span className="home-op__tag">{op.tagline}</span>}
                  </span>
                  <span className="home-op__chev" aria-hidden="true">
                    <ChevronRight size={18} />
                  </span>
                </Link>
                <div className="home-op__foot">
                  <span className="home-op__meta">
                    {routeCount(op.id)} {routeCount(op.id) === 1 ? "route" : "routes"}
                    {op.area ? ` · ${op.area}` : ""}
                  </span>
                  <Link
                    to={`/operators/${encodeURIComponent(op.id)}`}
                    className="home-op__profile"
                    aria-label={`View ${op.name} profile`}
                  >
                    View profile <ChevronRight size={13} aria-hidden="true" />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* ---------- New to buses ---------- */}
      <section className="home-section" aria-labelledby="home-guide-title">
        <Link to="/guide" className="home-guide" aria-labelledby="home-guide-title">
          <div className="home-guide__copy">
            <span className="home-guide__eyebrow">
              <Sparkles size={13} aria-hidden="true" /> New to buses?
            </span>
            <h2 id="home-guide-title" className="home-guide__title">
              Never taken a bus? We'll walk you through it.
            </h2>
            <p className="home-guide__text">Six friendly steps — from finding your stop to getting off at the right one.</p>
            <span className="home-guide__cta">
              Open the bus guide <ArrowRight size={15} aria-hidden="true" />
            </span>
          </div>
          <div className="home-guide__art" aria-hidden="true">
            <svg viewBox="0 0 150 170" fill="none" className="home-guide__path">
              <path
                d="M22 154 C 60 154 40 106 84 104 S 132 86 118 52 S 138 22 142 14"
                stroke="rgba(248,245,236,0.5)"
                strokeWidth="4"
                strokeLinecap="round"
                strokeDasharray="1 11"
              />
              <circle cx="22" cy="154" r="7" fill="#F4B23F" stroke="#0E6B4F" strokeWidth="3" />
              <circle cx="84" cy="104" r="6" fill="#F8F5EC" stroke="#0E6B4F" strokeWidth="3" />
              <circle cx="118" cy="52" r="6" fill="#F8F5EC" stroke="#0E6B4F" strokeWidth="3" />
              <circle cx="142" cy="14" r="7" fill="#F4B23F" stroke="#0E6B4F" strokeWidth="3" />
            </svg>
            <span className="home-guide__pin">
              <Bus size={22} />
            </span>
          </div>
        </Link>

        <Link to="/guide#paying-for-someone" className="home-pay" aria-label="Paying for someone without a phone? Learn how in the bus guide">
          <span className="home-pay__icon" aria-hidden="true">
            <UserPlus size={19} />
          </span>
          <span className="home-pay__body">
            <span className="home-pay__title">Paying for someone without a phone?</span>
            <span className="home-pay__desc">
              Add friends to your pass — the driver sees how many of you are boarding and where you're getting off.
            </span>
          </span>
          <span className="home-pay__chev" aria-hidden="true">
            <ChevronRight size={18} />
          </span>
        </Link>
      </section>

      <p className="home-foot">Limpopo pilot v0.2 · Buses are simulated · Fictional operators · Demo credits only</p>
    </div>
  );
}
