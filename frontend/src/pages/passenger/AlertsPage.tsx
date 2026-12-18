import { useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  ChevronRight,
  CircleCheck,
  Clock,
  Info,
  Megaphone,
  Radio,
  Route as RouteIcon,
  TriangleAlert,
  Wrench,
  WifiOff,
} from "lucide-react";
import {
  BackButton,
  Badge,
  ErrorState,
  LiveDot,
  RouteBadge,
  Skeleton,
} from "../../components/ui";
import type { BadgeTone } from "../../components/ui";
import { api } from "../../lib/api";
import { formatDateTime, formatRelative, formatTime } from "../../lib/format";
import { useDocumentTitle, useLive, useNow } from "../../lib/hooks";
import type { AlertSeverity, AlertType, RouteSummary, ServiceAlert } from "../../lib/types";
import "./AlertsPage.css";

interface RouteLookup {
  id: string;
  code: string;
  name: string;
  color: string;
  kind: RouteSummary["kind"];
}

interface TypeMeta {
  label: string;
  icon: ReactNode;
}

function typeMeta(type: AlertType): TypeMeta {
  switch (type) {
    case "breakdown":
      return { label: "Breakdown", icon: <Wrench size={17} aria-hidden="true" /> };
    case "accident":
      return { label: "Accident", icon: <TriangleAlert size={17} aria-hidden="true" /> };
    case "delay":
      return { label: "Delay", icon: <Clock size={17} aria-hidden="true" /> };
    case "diversion":
      return { label: "Diversion", icon: <RouteIcon size={17} aria-hidden="true" /> };
    default:
      return { label: "Information", icon: <Info size={17} aria-hidden="true" /> };
  }
}

function severityTone(severity: AlertSeverity): BadgeTone {
  if (severity === "critical") return "red";
  if (severity === "warning") return "amber";
  return "blue";
}

function severityLabel(severity: AlertSeverity): string {
  if (severity === "critical") return "Critical";
  if (severity === "warning") return "Warning";
  return "Info";
}

function sourceMeta(source: ServiceAlert["source"]): { label: string; tone: BadgeTone; icon: ReactNode } {
  if (source === "driver") {
    return { label: "Driver report", tone: "amber", icon: <Radio size={12} aria-hidden="true" /> };
  }
  if (source === "operator") {
    return { label: "Operator update", tone: "neutral", icon: <Megaphone size={12} aria-hidden="true" /> };
  }
  return { label: "TransitHub notice", tone: "neutral", icon: <Info size={12} aria-hidden="true" /> };
}

function AlertsSkeleton() {
  return (
    <div className="alerts-list" aria-hidden="true">
      {[0, 1].map((i) => (
        <div key={i} className="alerts-card alerts-card--skeleton">
          <div className="alerts-card__top">
            <Skeleton width={40} height={40} radius={13} />
            <div className="grow stack-sm">
              <Skeleton width={116} height={20} radius={99} />
              <Skeleton width="78%" height={19} />
            </div>
          </div>
          <Skeleton width="100%" height={14} />
          <Skeleton width="92%" height={14} />
          <div className="row between">
            <Skeleton width={148} height={26} radius={10} />
            <Skeleton width={90} height={24} radius={99} />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function AlertsPage() {
  useDocumentTitle("Service alerts");
  const now = useNow(30000);
  const { live, error, refresh } = useLive(2000);
  const [routeList, setRouteList] = useState<RouteLookup[]>([]);

  useEffect(() => {
    let alive = true;
    api
      .getRoutes()
      .then((res) => {
        if (!alive) return;
        setRouteList(
          (res.routes ?? []).map((r) => ({ id: r.id, code: r.code, name: r.name, color: r.color, kind: r.kind }))
        );
      })
      .catch(() => {
        /* route colours are a nice-to-have; alerts still render without them */
      });
    return () => {
      alive = false;
    };
  }, []);

  const routeById = useMemo<Record<string, RouteLookup>>(() => {
    const map: Record<string, RouteLookup> = {};
    for (const r of routeList) map[r.id] = r;
    return map;
  }, [routeList]);

  const alerts = useMemo<ServiceAlert[] | null>(() => {
    if (!live) return null;
    return [...(live.alerts ?? [])]
      .filter((a) => a.active !== false)
      .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
  }, [live]);

  const activeCount = alerts?.length ?? 0;

  return (
    <div className="page alerts">
      {/* ---------- Header ---------- */}
      <header className="alerts-head">
        <div className="alerts-head__bar">
          <BackButton fallback="/" label="Go back" />
          <span className="alerts-head__live">
            <LiveDot /> Live updates
          </span>
        </div>
        <h1 className="alerts-title">Service alerts</h1>
        <p className="alerts-sub">Delays, diversions and disruptions — updated by operators and drivers.</p>
      </header>

      {alerts && (
        <div className="alerts-meta">
          <span className="alerts-meta__count" aria-live="polite">
            {activeCount === 0 ? "No active alerts" : `${activeCount} active ${activeCount === 1 ? "alert" : "alerts"}`}
          </span>
          <span className="alerts-meta__sort">
            <Clock size={12} aria-hidden="true" /> Newest first
          </span>
        </div>
      )}

      {alerts && error && (
        <div className="alerts-warn" role="status">
          <WifiOff size={14} aria-hidden="true" />
          <span className="grow">Live updates paused — showing the last update.</span>
          <button type="button" className="alerts-warn__retry" onClick={() => void refresh()}>
            Retry
          </button>
        </div>
      )}

      {/* ---------- Body ---------- */}
      {alerts === null && error && (
        <div className="alerts-state-card">
          <ErrorState
            title="We couldn't load service alerts"
            message={error.message || "Check your connection and try again."}
            onRetry={() => void refresh()}
          />
        </div>
      )}

      {alerts === null && !error && <AlertsSkeleton />}

      {alerts && alerts.length === 0 && (
        <div className="alerts-empty">
          <span className="alerts-empty__icon" aria-hidden="true">
            <CircleCheck size={34} />
          </span>
          <h2 className="alerts-empty__title">All clear</h2>
          <p className="alerts-empty__text">
            No active alerts right now. We'll show delays, diversions and disruptions here as soon as an operator or driver
            reports them.
          </p>
          {routeList.length > 0 && (
            <div className="alerts-empty__routes" aria-hidden="true">
              {routeList.map((r) => (
                <RouteBadge key={r.id} code={r.code} color={r.color} />
              ))}
            </div>
          )}
          {routeList.length > 0 && <p className="alerts-empty__checked">{routeList.length} routes checked — nothing to report.</p>}
          <div className="alerts-empty__actions">
            <Link to="/routes" className="btn btn--primary">
              Find a bus <ArrowRight size={15} aria-hidden="true" />
            </Link>
            <Link to="/" className="btn btn--secondary">
              Back to home
            </Link>
          </div>
        </div>
      )}

      {alerts && alerts.length > 0 && (
        <ul className="alerts-list" aria-label="Active service alerts">
          {alerts.map((alert) => {
            const type = typeMeta(alert.type);
            const sevTone = severityTone(alert.severity);
            const source = sourceMeta(alert.source);
            const route = alert.route_id ? routeById[alert.route_id] : undefined;
            const timeAgo = formatRelative(alert.created_at, now) || "just now";
            return (
              <li key={alert.id}>
                <article
                  className={`alerts-card alerts-card--${alert.severity}`}
                  aria-labelledby={`alert-title-${alert.id}`}
                >
                  <div className="alerts-card__top">
                    <span className="alerts-card__icon" aria-hidden="true">
                      {type.icon}
                    </span>
                    <div className="alerts-card__heading">
                      <div className="alerts-card__tags">
                        <Badge
                          tone={sevTone}
                          icon={
                            alert.severity === "info" ? (
                              <Info size={12} aria-hidden="true" />
                            ) : (
                              <TriangleAlert size={12} aria-hidden="true" />
                            )
                          }
                        >
                          {severityLabel(alert.severity)}
                        </Badge>
                        <span className="alerts-card__type">{type.label}</span>
                      </div>
                      <h2 id={`alert-title-${alert.id}`} className="alerts-card__title">
                        {alert.title}
                      </h2>
                    </div>
                  </div>

                  <p className="alerts-card__msg">{alert.message}</p>

                  <div className="alerts-card__route-row">
                    {alert.route_id ? (
                      <Link
                        to={`/routes/${encodeURIComponent(alert.route_id)}`}
                        className="alerts-route"
                        aria-label={`View route ${alert.route_code ?? ""}${route ? `: ${route.name}` : ""}`}
                      >
                        <RouteBadge code={alert.route_code ?? "?"} color={route?.color ?? "var(--ink-2)"} />
                        <span className="alerts-route__name">{route?.name ?? "View route"}</span>
                        <ChevronRight size={14} aria-hidden="true" />
                      </Link>
                    ) : alert.route_code ? (
                      <span className="alerts-route alerts-route--static">
                        <RouteBadge code={alert.route_code} color={route?.color ?? "var(--ink-2)"} />
                        <span className="alerts-route__name">{route?.name ?? "Route"}</span>
                      </span>
                    ) : (
                      <span className="alerts-route alerts-route--static">
                        <span className="alerts-route__all">
                          <RouteIcon size={13} aria-hidden="true" /> All routes
                        </span>
                      </span>
                    )}
                    {alert.operator_name &&
                      (alert.operator_id ? (
                        <Link
                          to={`/operators/${encodeURIComponent(alert.operator_id)}`}
                          className="alerts-card__op alerts-card__op--link"
                          aria-label={`${alert.operator_name} — view operator profile`}
                        >
                          {alert.operator_name} <ChevronRight size={12} aria-hidden="true" />
                        </Link>
                      ) : (
                        <span className="alerts-card__op">{alert.operator_name}</span>
                      ))}
                  </div>

                  <div className="alerts-card__foot">
                    <Badge tone={source.tone} icon={source.icon}>
                      <span className="sr-only">Source: </span>
                      {source.label}
                    </Badge>
                    <span className="alerts-card__timing" title={formatDateTime(alert.created_at)}>
                      <Clock size={12} aria-hidden="true" /> {timeAgo}
                      {alert.expires_at ? ` · until ${formatTime(alert.expires_at)}` : ""}
                    </span>
                  </div>
                </article>
              </li>
            );
          })}
        </ul>
      )}

      {/* ---------- Explainer ---------- */}
      {activeCount > 0 && (
        <div className="alerts-note">
          <Info size={15} aria-hidden="true" />
          <div>
            <strong>How alerts work</strong>
            <p>
              Alerts appear here as soon as an operator or driver reports them, and disappear when they expire or are resolved.
              Tap a route to see its live buses and latest times.
            </p>
          </div>
        </div>
      )}

      <p className="alerts-foot">
        Limpopo pilot v0.2 · Demo: sample alerts from fictional operators · Bus positions are simulated · Updates arrive live
        every 2 seconds
      </p>
    </div>
  );
}
