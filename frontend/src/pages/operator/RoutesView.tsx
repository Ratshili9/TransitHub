import type { CSSProperties } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, Bus, BusFront, Route as RouteIcon } from "lucide-react";
import { Badge, EmptyState, RouteBadge } from "../../components/ui";
import { formatNumber, formatRand } from "../../lib/format";
import type { OperatorOverview } from "../../lib/types";
import { onTimeTone, routeKindLabel } from "./operatorMeta";

/** Routes workspace — performance cards built only from fields present in the overview. */
export default function RoutesView({ data }: { data: OperatorOverview }) {
  const { routes } = data;
  const totalPax = routes.reduce((sum, route) => sum + route.passengers_today, 0);
  const totalCredits = routes.reduce((sum, route) => sum + route.credits_today, 0);
  const liveBuses = routes.reduce((sum, route) => sum + route.live_buses, 0);
  const top = routes.reduce<(typeof routes)[number] | null>(
    (best, route) => (best === null || route.passengers_today > best.passengers_today ? route : best),
    null
  );

  if (routes.length === 0) {
    return (
      <section className="op-card">
        <EmptyState
          icon={<RouteIcon size={24} aria-hidden="true" />}
          title="No routes configured yet"
          description="Routes assigned to this operator will appear here with boardings, fare value and on-time performance."
        />
      </section>
    );
  }

  return (
    <div className="op-routes">
      <section className="op-strip" aria-label="Route portfolio summary">
        <div className="op-strip__item">
          <span className="op-strip__label">Routes in service</span>
          <span className="op-strip__value">{formatNumber(routes.length)}</span>
          <span className="op-strip__hint">
            {liveBuses} {liveBuses === 1 ? "bus" : "buses"} live across them now
          </span>
        </div>
        <div className="op-strip__item">
          <span className="op-strip__label">Boardings today</span>
          <span className="op-strip__value">{formatNumber(totalPax)}</span>
          <span className="op-strip__hint">Walk-ups + app boardings</span>
        </div>
        <div className="op-strip__item">
          <span className="op-strip__label">Fare value today</span>
          <span className="op-strip__value">{formatRand(totalCredits)}</span>
          <span className="op-strip__hint">{formatNumber(totalCredits)} credits redeemed, demo</span>
        </div>
        <div className="op-strip__item">
          <span className="op-strip__label">Top route today</span>
          <span className="op-strip__value">
            {top ? top.route_code : "—"}
            {top && <span className="op-routechip-dot" style={{ background: top.color }} aria-hidden="true" />}
          </span>
          <span className="op-strip__hint">
            {top
              ? `${formatNumber(top.passengers_today)} boardings · ${top.route_name}`
              : "No boardings yet today"}
          </span>
        </div>
      </section>

      <div className="op-routegrid">
        {routes.map((route) => {
          const pct = Math.max(0, Math.min(100, route.on_time_percent));
          const tone = onTimeTone(route.on_time_percent);
          const share = totalPax > 0 ? Math.round((route.passengers_today / totalPax) * 100) : 0;
          const isCoach = route.kind === "long_distance";
          return (
            <article
              key={route.route_id}
              className="op-routecard"
              style={{ "--route": route.color } as CSSProperties}
              aria-labelledby={`op-route-${route.route_id}`}
            >
              <div className="op-routecard__top">
                <RouteBadge code={route.route_code} color={route.color} />
                <div className="op-routecard__titlewrap">
                  <h3 className="op-routecard__name" id={`op-route-${route.route_id}`}>
                    {route.route_name}
                  </h3>
                  <div className="op-routecard__tags">
                    <Badge tone={isCoach ? "violet" : "green"} icon={isCoach ? <BusFront size={12} aria-hidden="true" /> : <Bus size={12} aria-hidden="true" />}>
                      {routeKindLabel(route.kind)}
                    </Badge>
                    <span className="op-routecard__live">
                      <span className="op-routecard__livedot" aria-hidden="true" />
                      {route.live_buses} {route.live_buses === 1 ? "bus" : "buses"} live
                    </span>
                  </div>
                </div>
              </div>

              <div className="op-routecard__hero">
                <div className="op-routecard__stat">
                  <span className="op-metro-label">Passengers today</span>
                  <span className="op-routecard__big">{formatNumber(route.passengers_today)}</span>
                </div>
                <div className="op-routecard__stat">
                  <span className="op-metro-label">Credits today</span>
                  <span className="op-routecard__med mono">{formatRand(route.credits_today)}</span>
                </div>
              </div>

              <div className="op-routecard__meters">
                <div className="op-meter">
                  <div className="op-meter__head">
                    <span className="op-metro-label">On-time running</span>
                    <span className={`op-meter__value mono is-${tone}`}>{route.on_time_percent}%</span>
                  </div>
                  <span className="op-minibar op-minibar--wide" aria-hidden="true">
                    <span className={`is-${tone}`} style={{ width: `${pct}%` }} />
                  </span>
                </div>
                <div className="op-meter">
                  <div className="op-meter__head">
                    <span className="op-metro-label">Share of today's boardings</span>
                    <span className="op-meter__value mono">{share}%</span>
                  </div>
                  <span className="op-minibar op-minibar--wide" aria-hidden="true">
                    <span className="op-meter__share" style={{ width: `${share}%`, background: route.color }} />
                  </span>
                </div>
              </div>

              <div className="op-routecard__foot">
                <span className="op-routecard__fleetnote">
                  <BusFront size={14} aria-hidden="true" />
                  {route.live_buses === 0
                    ? "No buses running right now"
                    : `${route.live_buses} ${route.live_buses === 1 ? "bus" : "buses"} on the road`}
                </span>
                <Link
                  to={`/routes/${route.route_id}`}
                  className="op-linkbtn op-linkbtn--card"
                  aria-label={`View ${route.route_code} ${route.route_name} on the passenger app`}
                >
                  View on passenger app <ArrowUpRight size={14} aria-hidden="true" />
                </Link>
              </div>
            </article>
          );
        })}
      </div>

      <p className="op-routes__note">
        <strong>Demo analytics:</strong> boardings include walk-ups and app passes; on-time running is a seeded demo metric.
        Live buses counts trips on the road right now. Open a route in the passenger app for the schedule, stops and alerts.
      </p>
    </div>
  );
}
