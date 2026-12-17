import { BusFront, MapPin, PauseCircle, UserRound } from "lucide-react";
import { Badge, CrowdingPill, EmptyState, LiveDot, RouteBadge } from "../../components/ui";
import { formatEta, formatNumber } from "../../lib/format";
import type { OperatorOverview } from "../../lib/types";
import { averageLoad, loadTone, routeKindLabel, statusMeta, totalOnBoard } from "./operatorMeta";

/** Full fleet workspace — semantic table with all live-operations columns. */
export default function FleetView({ data }: { data: OperatorOverview }) {
  const { fleet, routes, operator } = data;
  const running = fleet.filter((row) => row.status === "running").length;
  const suspended = fleet.filter((row) => row.status === "suspended").length;
  const onboard = totalOnBoard(fleet);
  const avg = averageLoad(fleet);

  return (
    <div className="op-fleet">
      <section className="op-strip" aria-label="Fleet summary">
        <div className="op-strip__item">
          <span className="op-strip__label">On the road</span>
          <span className="op-strip__value">
            {formatNumber(running)}
            <span className="op-strip__of">/ {formatNumber(fleet.length)}</span>
          </span>
          <span className="op-strip__hint">{running === fleet.length && fleet.length > 0 ? "The whole fleet is running" : "Buses running right now"}</span>
        </div>
        <div className="op-strip__item">
          <span className="op-strip__label">Passengers on board</span>
          <span className="op-strip__value">{formatNumber(onboard)}</span>
          <span className="op-strip__hint">Estimated across the fleet</span>
        </div>
        <div className="op-strip__item">
          <span className="op-strip__label">Average load</span>
          <span className="op-strip__value">{avg}%</span>
          <span className="op-strip__hint">Of seated capacity, estimated</span>
        </div>
        <div className="op-strip__item">
          <span className="op-strip__label">Suspended trips</span>
          <span className="op-strip__value">{formatNumber(suspended)}</span>
          <span className="op-strip__hint">{suspended > 0 ? "Paused by driver incidents" : "No trips paused right now"}</span>
        </div>
      </section>

      <section className="op-card op-fleet-card" aria-labelledby="op-fleet-title">
        <header className="op-card__head">
          <div>
            <div className="op-card__eyebrow">Live operations</div>
            <h2 className="op-card__title" id="op-fleet-title">
              {operator.short_name} fleet
            </h2>
            <p className="op-card__sub">
              Every bus in the fleet, with its driver, next stop and estimated load. Refreshes every 3 seconds from the demo
              sim.
            </p>
          </div>
          <span className="op-fleet__chip">
            <LiveDot /> Live feed
          </span>
        </header>

        {fleet.length === 0 ? (
          <EmptyState
            icon={<BusFront size={24} aria-hidden="true" />}
            title="No buses in this fleet"
            description="Buses assigned to this operator will appear here with their route, driver and live load."
          />
        ) : (
          <>
          <div className="op-tablewrap" role="region" aria-label={`Fleet table for ${operator.name}`} tabIndex={0}>
            <table className="op-table op-fleet-table">
              <caption className="sr-only">
                {operator.name} fleet: bus label, registration, driver, route, status, next stop and ETA, estimated onboard
                count against capacity, and crowding.
              </caption>
              <thead>
                <tr>
                  <th scope="col">Bus &amp; driver</th>
                  <th scope="col">Route</th>
                  <th scope="col">Status</th>
                  <th scope="col">Next stop</th>
                  <th scope="col">Onboard / capacity</th>
                  <th scope="col">Crowding</th>
                </tr>
              </thead>
              <tbody>
                {fleet.map((row) => {
                  const status = statusMeta(row.status);
                  const tone = loadTone(row.crowding, row.occupancy_percent);
                  const pct = Math.max(0, Math.min(100, row.occupancy_percent));
                  const eta = formatEta(row.next_stop_eta_minutes);
                  const kind = routes.find((route) => route.route_id === row.route_id)?.kind;
                  return (
                    <tr key={row.trip_id}>
                      <th scope="row">
                        <span className="op-table__buscell">
                          <span className="op-bustile" aria-hidden="true">
                            <BusFront size={16} />
                          </span>
                          <span className="op-table__busmeta">
                            <span className="op-table__busname">
                              {row.bus_label}
                              <span className="op-table__reg mono">{row.registration}</span>
                            </span>
                            <span className="op-table__driver">
                              <UserRound size={12} aria-hidden="true" /> {row.driver_name}
                            </span>
                          </span>
                        </span>
                      </th>
                      <td>
                        <span className="op-table__route">
                          <RouteBadge code={row.route_code} color={row.route_color} />
                          <span className="op-table__routemeta">
                            <span className="op-table__routename">{row.route_name}</span>
                            {kind && <span className="op-table__routekind">{routeKindLabel(kind)}</span>}
                          </span>
                        </span>
                      </td>
                      <td>
                        <span className="op-table__status">
                          <Badge tone={status.tone} dot>
                            {status.label}
                          </Badge>
                          {status.live ? (
                            <span className="op-liveflag">
                              <LiveDot /> Live
                            </span>
                          ) : row.status === "suspended" ? (
                            <span className="op-liveflag op-liveflag--paused">
                              <PauseCircle size={11} aria-hidden="true" /> Paused
                            </span>
                          ) : null}
                        </span>
                      </td>
                      <td>
                        {row.next_stop_name ? (
                          <span className="op-table__next">
                            <span className="op-table__stopname">
                              <MapPin size={13} aria-hidden="true" /> {row.next_stop_name}
                            </span>
                            <span className="op-table__eta">{eta === "Due" ? "Due now" : `in ${eta}`}</span>
                          </span>
                        ) : (
                          <span className="op-table__eta">At destination</span>
                        )}
                      </td>
                      <td>
                        <div className="op-loadcell">
                          <div className="op-loadline">
                            <span className="op-loadline__count mono">
                              {row.onboard} <span>/ {row.capacity}</span>
                            </span>
                            <span className="op-loadline__pct mono">{pct}%</span>
                          </div>
                          <span
                            className="op-loadbar"
                            role="img"
                            aria-label={`Estimated load ${pct} percent: ${row.onboard} of ${row.capacity} seats`}
                          >
                            <span className={`op-loadbar__fill is-${tone}`} style={{ width: `${pct}%` }} />
                          </span>
                        </div>
                      </td>
                      <td>
                        <CrowdingPill crowding={row.crowding} occupancyPercent={pct} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Compact stacked cards for phones — the semantic table above is hidden under 700px */}
          <ul className="op-fleet-cards" aria-label={`${operator.name} fleet — compact list`}>
            {fleet.map((row) => {
              const status = statusMeta(row.status);
              const tone = loadTone(row.crowding, row.occupancy_percent);
              const pct = Math.max(0, Math.min(100, row.occupancy_percent));
              const eta = formatEta(row.next_stop_eta_minutes);
              const kind = routes.find((route) => route.route_id === row.route_id)?.kind;
              return (
                <li key={row.trip_id} className="op-fleet-item">
                  <div className="op-fleet-item__head">
                    <span className="op-table__buscell">
                      <span className="op-bustile" aria-hidden="true">
                        <BusFront size={16} />
                      </span>
                      <span className="op-table__busmeta">
                        <span className="op-table__busname">
                          {row.bus_label}
                          <span className="op-table__reg mono">{row.registration}</span>
                        </span>
                        <span className="op-table__driver">
                          <UserRound size={12} aria-hidden="true" /> {row.driver_name}
                        </span>
                      </span>
                    </span>
                    <span className="op-table__status">
                      <Badge tone={status.tone} dot>
                        {status.label}
                      </Badge>
                      {status.live ? (
                        <span className="op-liveflag">
                          <LiveDot /> Live
                        </span>
                      ) : row.status === "suspended" ? (
                        <span className="op-liveflag op-liveflag--paused">
                          <PauseCircle size={11} aria-hidden="true" /> Paused
                        </span>
                      ) : null}
                    </span>
                  </div>

                  <div className="op-fleet-item__route">
                    <RouteBadge code={row.route_code} color={row.route_color} />
                    <span className="op-fleet-item__routename">{row.route_name}</span>
                    {kind && <span className="op-fleet-item__kind">{routeKindLabel(kind)}</span>}
                  </div>

                  <div className="op-fleet-item__grid">
                    <div className="op-fleet-item__cell">
                      <span className="op-metro-label">Next stop</span>
                      {row.next_stop_name ? (
                        <>
                          <span className="op-snap__stopname">
                            <MapPin size={12} aria-hidden="true" />
                            {row.next_stop_name}
                          </span>
                          <span className="op-snap__eta">{eta === "Due" ? "Due now" : `in ${eta}`}</span>
                        </>
                      ) : (
                        <span className="op-snap__eta">At destination</span>
                      )}
                    </div>
                    <div className="op-fleet-item__cell">
                      <span className="op-metro-label">Onboard / capacity</span>
                      <div className="op-loadcell">
                        <div className="op-loadline">
                          <span className="op-loadline__count mono">
                            {row.onboard} <span>/ {row.capacity}</span>
                          </span>
                          <span className="op-loadline__pct mono">{pct}%</span>
                        </div>
                        <span
                          className="op-loadbar"
                          role="img"
                          aria-label={`Estimated load ${pct} percent: ${row.onboard} of ${row.capacity} seats`}
                        >
                          <span className={`op-loadbar__fill is-${tone}`} style={{ width: `${pct}%` }} />
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="op-fleet-item__foot">
                    <CrowdingPill crowding={row.crowding} occupancyPercent={pct} />
                    <span className="op-fleet-item__note">Occupancy is an estimate</span>
                  </div>
                </li>
              );
            })}
          </ul>
          </>
        )}

        <p className="op-fleet__note">
          <strong>Demo data:</strong> buses are simulated and occupancy is an estimate from app passes and driver walk-up
          counts — not a sensor or automatic passenger counter. “Live” means the demo simulation is ticking.
        </p>
      </section>
    </div>
  );
}
