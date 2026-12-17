import type { OperatorOverview, ServiceAlert } from "../../lib/types";
import ActivityFeed from "./ActivityFeed";
import AlertsPanel from "./AlertsPanel";
import FleetSnapshot from "./FleetSnapshot";
import HourlyChart from "./HourlyChart";
import KpiRow from "./KpiRow";
import RoutePerformance from "./RoutePerformance";
import type { OpView } from "./operatorMeta";

export interface OverviewViewProps {
  data: OperatorOverview;
  alerts: ServiceAlert[];
  now: number;
  resolvingId: string | null;
  onNavigate: (view: OpView) => void;
  onNewAlert: () => void;
  onResolve: (alertId: string) => void;
}

/** Overview: KPIs → demand chart → route performance → fleet snapshot, with alerts + activity alongside. */
export default function OverviewView({
  data,
  alerts,
  now,
  resolvingId,
  onNavigate,
  onNewAlert,
  onResolve,
}: OverviewViewProps) {
  return (
    <div className="op-overview">
      <KpiRow kpis={data.kpis} operator={data.operator} alertsCount={alerts.length} />

      <div className="op-dash">
        <div className="op-dash__main">
          <HourlyChart data={data.hourly_boardings} />
          <RoutePerformance routes={data.routes} onOpenRoutes={() => onNavigate("routes")} />
          <FleetSnapshot fleet={data.fleet} onViewFleet={() => onNavigate("fleet")} />
        </div>

        <div className="op-dash__side">
          <AlertsPanel
            alerts={alerts}
            routes={data.routes}
            now={now}
            onResolve={onResolve}
            resolvingId={resolvingId}
            onNewAlert={onNewAlert}
            onOpenAlerts={() => onNavigate("alerts")}
          />
          <ActivityFeed items={data.recent_activity} now={now} />
        </div>
      </div>
    </div>
  );
}
