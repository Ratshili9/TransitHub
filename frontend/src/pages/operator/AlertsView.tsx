import { CheckCircle2, Info } from "lucide-react";
import type { OperatorOverview, ServiceAlert } from "../../lib/types";
import AlertComposer from "./AlertComposer";
import AlertItem from "./AlertItem";

export interface AlertsViewProps {
  data: OperatorOverview;
  alerts: ServiceAlert[];
  now: number;
  resolvingId: string | null;
  onResolve: (alertId: string) => void;
  onPublished: (alert: ServiceAlert) => Promise<void> | void;
  onAuthLost: (caught?: unknown) => void;
}

/** Alerts workspace: live list + always-visible composer. */
export default function AlertsView({
  data,
  alerts,
  now,
  resolvingId,
  onResolve,
  onPublished,
  onAuthLost,
}: AlertsViewProps) {
  return (
    <div className="op-alerts-layout">
      <section className="op-card op-alertsworkspace" aria-labelledby="op-alertsworkspace-title">
        <header className="op-card__head">
          <div>
            <div className="op-card__eyebrow">Passenger-facing</div>
            <h2 className="op-card__title" id="op-alertsworkspace-title">
              Active alerts
              {alerts.length > 0 && <span className="op-count">{alerts.length}</span>}
            </h2>
            <p className="op-card__sub">
              Newest first. Alerts stay live until they expire or you resolve them — passengers see changes immediately.
            </p>
          </div>
        </header>

        {alerts.length === 0 ? (
          <div className="op-empty">
            <span className="op-empty__icon op-empty__icon--ok" aria-hidden="true">
              <CheckCircle2 size={24} />
            </span>
            <div>
              <div className="op-empty__title">No active alerts</div>
              <div className="op-empty__desc">
                Passengers are seeing an all-clear right now. Use the composer to publish a delay, diversion, disruption or
                information notice — it appears in the passenger app straight away.
              </div>
            </div>
          </div>
        ) : (
          <ul className="op-alertlist op-alertlist--detail">
            {alerts.map((alert) => (
              <li key={alert.id}>
                <AlertItem
                  alert={alert}
                  now={now}
                  routes={data.routes}
                  onResolve={onResolve}
                  resolving={resolvingId === alert.id}
                  detailed
                />
              </li>
            ))}
          </ul>
        )}

        <div className="op-notice op-alertsworkspace__note">
          <Info size={15} aria-hidden="true" />
          <span>
            <strong>Where alerts appear:</strong> passenger Home, the alerts page and the relevant route pages. Driver
            incidents reported in the driver console show up in this list too — resolving one removes it from the passenger
            app immediately. Network-wide alerts appear on Home and the alerts page.
          </span>
        </div>
      </section>

      <aside className="op-compose-col" aria-label="Publish a service alert">
        <AlertComposer
          operatorName={data.operator.name}
          routes={data.routes}
          variant="inline"
          onPublished={onPublished}
          onAuthLost={onAuthLost}
        />
      </aside>
    </div>
  );
}
