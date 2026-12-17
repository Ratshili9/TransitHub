import { ArrowRight, BusFront, MapPin } from "lucide-react";
import { Badge, CrowdingPill, LiveDot, RouteBadge } from "../../components/ui";
import { formatEta } from "../../lib/format";
import type { OperatorFleetRow } from "../../lib/types";
import { loadTone, statusMeta } from "./operatorMeta";

/** Compact fleet read-out on the Overview — the full table lives in the Fleet view. */
export default function FleetSnapshot({
  fleet,
  onViewFleet,
}: {
  fleet: OperatorFleetRow[];
  onViewFleet: () => void;
}) {
  return (
    <section className="op-card op-snap" aria-labelledby="op-snap-title">
      <header className="op-card__head">
        <div>
          <div className="op-card__eyebrow">Live operations</div>
          <h2 className="op-card__title" id="op-snap-title">
            Fleet snapshot
          </h2>
          <p className="op-card__sub">
            {fleet.length === 0
              ? "No buses are registered to this operator."
              : `${fleet.length} ${fleet.length === 1 ? "bus" : "buses"} — live position, next stop and estimated load.`}
          </p>
        </div>
        <button type="button" className="op-linkbtn" onClick={onViewFleet}>
          View fleet <ArrowRight size={14} aria-hidden="true" />
        </button>
      </header>

      {fleet.length === 0 ? (
        <p className="op-card__empty">There are no buses in this operator's fleet yet.</p>
      ) : (
        <div className="op-snap__scroll">
          <div className="op-snap__head" aria-hidden="true">
            <span>Bus</span>
            <span>Route</span>
            <span>Status</span>
            <span>Next stop</span>
            <span>Estimated load</span>
            <span>Crowding</span>
          </div>
          <ul className="op-snap__rows">
            {fleet.map((row) => {
              const status = statusMeta(row.status);
              const tone = loadTone(row.crowding, row.occupancy_percent);
              const pct = Math.max(0, Math.min(100, row.occupancy_percent));
              const eta = formatEta(row.next_stop_eta_minutes);
              return (
                <li key={row.trip_id} className="op-snap__row">
                  <span className="op-snap__bus">
                    <span className="op-bustile" aria-hidden="true">
                      <BusFront size={16} />
                    </span>
                    <span className="op-snap__busmeta">
                      <span className="op-snap__busname">{row.bus_label}</span>
                      <span className="op-snap__reg mono">{row.registration}</span>
                    </span>
                  </span>

                  <span className="op-snap__route" title={`${row.route_code} · ${row.route_name}`}>
                    <RouteBadge code={row.route_code} color={row.route_color} />
                  </span>

                  <span className="op-snap__status">
                    <Badge tone={status.tone} dot>
                      {status.label}
                    </Badge>
                    {status.live && (
                      <span className="op-liveflag">
                        <LiveDot /> Live
                      </span>
                    )}
                  </span>

                  <span className="op-snap__next">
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
                  </span>

                  <span className="op-snap__load">
                    <span className="op-loadline">
                      <span className="op-loadline__count mono">
                        {row.onboard} <span>/ {row.capacity}</span>
                      </span>
                      <span className="op-loadline__pct mono">{pct}%</span>
                    </span>
                    <span
                      className="op-loadbar"
                      role="img"
                      aria-label={`Estimated load ${pct} percent: ${row.onboard} of ${row.capacity} seats`}
                    >
                      <span className={`op-loadbar__fill is-${tone}`} style={{ width: `${pct}%` }} />
                    </span>
                  </span>

                  <span className="op-snap__crowd">
                    <CrowdingPill crowding={row.crowding} occupancyPercent={pct} />
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      )}
      <p className="op-snap__note">
        Demo: buses are simulated. Occupancy is an estimate from app passes and driver walk-up counts — not a sensor.
      </p>
    </section>
  );
}
