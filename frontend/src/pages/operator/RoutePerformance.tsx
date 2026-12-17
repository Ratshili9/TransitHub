import { ArrowRight, BusFront, ChevronRight } from "lucide-react";
import { RouteBadge } from "../../components/ui";
import { formatNumber, formatRand } from "../../lib/format";
import type { OperatorRoutePerf } from "../../lib/types";
import { onTimeTone, routeKindLabel } from "./operatorMeta";

/**
 * Route performance list on the Overview. Each row is a single button that
 * jumps to the Routes workspace, so the whole row is one large target.
 */
export default function RoutePerformance({
  routes,
  onOpenRoutes,
}: {
  routes: OperatorRoutePerf[];
  onOpenRoutes: () => void;
}) {
  return (
    <section className="op-card op-rp" aria-labelledby="op-rp-title">
      <header className="op-card__head">
        <div>
          <div className="op-card__eyebrow">Network</div>
          <h2 className="op-card__title" id="op-rp-title">
            Route performance
          </h2>
          <p className="op-card__sub">Today's boardings, fare value and on-time running for each route.</p>
        </div>
        <button type="button" className="op-linkbtn" onClick={onOpenRoutes}>
          All routes <ArrowRight size={14} aria-hidden="true" />
        </button>
      </header>

      {routes.length === 0 ? (
        <p className="op-card__empty">No routes are configured for this operator yet.</p>
      ) : (
        <>
          <div className="op-rp__head" aria-hidden="true">
            <span>Route</span>
            <span className="is-num">Passengers</span>
            <span className="is-num">Credits</span>
            <span>On-time</span>
            <span />
          </div>
          <ul className="op-rp__rows">
            {routes.map((route) => {
              const tone = onTimeTone(route.on_time_percent);
              const pct = Math.max(0, Math.min(100, route.on_time_percent));
              return (
                <li key={route.route_id}>
                  <button
                    type="button"
                    className="op-rp__row"
                    onClick={onOpenRoutes}
                    aria-label={`${route.route_code} ${route.route_name}: ${formatNumber(route.passengers_today)} passengers today, ${formatRand(route.credits_today)} credits, ${route.on_time_percent}% on-time, ${route.live_buses} buses live. Open route performance.`}
                  >
                    <span className="op-rp__route">
                      <RouteBadge code={route.route_code} color={route.color} />
                      <span className="op-rp__nametext">
                        <span className="op-rp__name">{route.route_name}</span>
                        <span className="op-rp__meta">
                          {routeKindLabel(route.kind)}
                          <i aria-hidden="true" />
                          <BusFront size={11} aria-hidden="true" />
                          {route.live_buses} live
                        </span>
                      </span>
                    </span>
                    <span className="op-rp__num mono">{formatNumber(route.passengers_today)}</span>
                    <span className="op-rp__num mono op-rp__num--credits">{formatRand(route.credits_today)}</span>
                    <span className="op-rp__ontime">
                      <span className="op-mini-bar" aria-hidden="true">
                        <span className={`is-${tone}`} style={{ width: `${pct}%` }} />
                      </span>
                      <span className="op-rp__pct mono">{route.on_time_percent}%</span>
                    </span>
                    <ChevronRight size={16} className="op-rp__chev" aria-hidden="true" />
                  </button>
                </li>
              );
            })}
          </ul>
        </>
      )}
      <p className="op-rp__note">Demo analytics · boardings include walk-ups and app passes.</p>
    </section>
  );
}
