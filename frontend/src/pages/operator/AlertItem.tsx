import { Check, Clock, Globe2 } from "lucide-react";
import { Badge, Button } from "../../components/ui";
import { formatRelative, formatTime } from "../../lib/format";
import type { OperatorRoutePerf, ServiceAlert } from "../../lib/types";
import { alertTypeMeta, routeColorFor, severityMeta, sourceLabel } from "./operatorMeta";

export interface AlertItemProps {
  alert: ServiceAlert;
  now: number;
  routes: Pick<OperatorRoutePerf, "route_id" | "color">[];
  onResolve?: (alertId: string) => void;
  resolving?: boolean;
  /** Slightly more room + extra context for the Alerts workspace. */
  detailed?: boolean;
}

/**
 * One active alert. Always shows type icon + severity + route + source as text,
 * never colour alone. Pairs with the shared CrowdingPill/Badge language.
 */
export default function AlertItem({ alert, now, routes, onResolve, resolving = false, detailed = false }: AlertItemProps) {
  const typeMeta = alertTypeMeta(alert.type);
  const severity = severityMeta(alert.severity);
  const routeColor = routeColorFor(alert.route_id, routes);
  const isNetwork = !alert.route_id || !alert.route_code;

  return (
    <article className={`op-alert op-alert--${severity.tone} ${detailed ? "op-alert--detail" : ""}`.trim()}>
      <div className="op-alert__top">
        <span className={`op-alert__icon op-alert__icon--${severity.tone}`} aria-hidden="true">
          {typeMeta.icon}
        </span>
        <div className="op-alert__main">
          <h3 className="op-alert__title">{alert.title}</h3>
          <div className="op-alert__chips">
            {isNetwork ? (
              <span className="op-routechip op-routechip--network">
                <Globe2 size={11} aria-hidden="true" /> Network-wide
              </span>
            ) : (
              <span className="op-routechip" title={`Route ${alert.route_code}`}>
                <span
                  className="op-routechip__dot"
                  style={{ background: routeColor ?? "var(--ink-3)" }}
                  aria-hidden="true"
                />
                {alert.route_code}
              </span>
            )}
            <Badge tone={severity.tone} dot>
              {severity.label}
            </Badge>
            <span className="op-alert__type">{typeMeta.label}</span>
          </div>
        </div>
      </div>

      <p className="op-alert__msg">{alert.message}</p>

      <div className="op-alert__foot">
        <div className="op-alert__meta">
          <span className={`op-alert__source ${alert.source === "driver" ? "is-driver" : ""}`.trim()}>
            {alert.source === "driver" ? "Driver incident" : sourceLabel(alert.source)}
          </span>
          <span className="op-alert__dot" aria-hidden="true">
            ·
          </span>
          <span className="op-alert__time" title={formatTime(alert.created_at)}>
            <Clock size={12} aria-hidden="true" />
            {formatRelative(alert.created_at, now)}
          </span>
          {alert.expires_at && (
            <>
              <span className="op-alert__dot" aria-hidden="true">
                ·
              </span>
              <span className="op-alert__expiry">Ends {formatTime(alert.expires_at)}</span>
            </>
          )}
        </div>
        {onResolve && (
          <Button
            variant="secondary"
            size="sm"
            className="op-resolve-btn"
            icon={<Check size={14} aria-hidden="true" />}
            loading={resolving}
            onClick={() => onResolve(alert.id)}
            aria-label={`Resolve alert: ${alert.title}`}
          >
            Resolve
          </Button>
        )}
      </div>
    </article>
  );
}
