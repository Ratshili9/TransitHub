import { ArrowRight, CheckCircle2, Plus } from "lucide-react";
import { Button } from "../../components/ui";
import type { OperatorRoutePerf, ServiceAlert } from "../../lib/types";
import AlertItem from "./AlertItem";

/** "Active alerts" card on the Overview: newest alerts, inline resolve, composer entry point. */
export default function AlertsPanel({
  alerts,
  routes,
  now,
  onResolve,
  resolvingId,
  onNewAlert,
  onOpenAlerts,
}: {
  alerts: ServiceAlert[];
  routes: Pick<OperatorRoutePerf, "route_id" | "color">[];
  now: number;
  onResolve: (alertId: string) => void;
  resolvingId: string | null;
  onNewAlert: () => void;
  onOpenAlerts: () => void;
}) {
  return (
    <section className="op-card op-alertspanel" aria-labelledby="op-alertspanel-title">
      <header className="op-card__head op-alertspanel__head">
        <div>
          <div className="op-card__eyebrow">Passenger-facing</div>
          <h2 className="op-card__title" id="op-alertspanel-title">
            Active alerts
            {alerts.length > 0 && <span className="op-count">{alerts.length}</span>}
          </h2>
          <p className="op-card__sub">Shown to passengers on Home, route pages and the alerts feed.</p>
        </div>
        <Button variant="primary" size="sm" icon={<Plus size={15} aria-hidden="true" />} onClick={onNewAlert}>
          New alert
        </Button>
      </header>

      {alerts.length === 0 ? (
        <div className="op-empty op-empty--compact">
          <span className="op-empty__icon op-empty__icon--ok" aria-hidden="true">
            <CheckCircle2 size={22} />
          </span>
          <div>
            <div className="op-empty__title">No active alerts</div>
            <div className="op-empty__desc">
              Passengers are seeing an all-clear. Publish an alert to tell them about delays, diversions or disruptions.
            </div>
          </div>
        </div>
      ) : (
        <ul className="op-alertlist">
          {alerts.map((alert) => (
            <li key={alert.id}>
              <AlertItem
                alert={alert}
                now={now}
                routes={routes}
                onResolve={onResolve}
                resolving={resolvingId === alert.id}
              />
            </li>
          ))}
        </ul>
      )}

      <footer className="op-alertspanel__foot">
        <span>Driver incident reports also appear here.</span>
        <button type="button" className="op-linkbtn" onClick={onOpenAlerts}>
          Alerts workspace <ArrowRight size={14} aria-hidden="true" />
        </button>
      </footer>
    </section>
  );
}
