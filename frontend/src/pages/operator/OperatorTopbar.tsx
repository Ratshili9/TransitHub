import { CalendarDays, CloudOff, PauseCircle, RefreshCw } from "lucide-react";
import { LiveDot } from "../../components/ui";
import type { Operator } from "../../lib/types";
import {
  OVERVIEW_SUBTITLE,
  VIEW_COPY,
  greetingFor,
  sastDateLabel,
  updatedLabel,
  type OpView,
} from "./operatorMeta";

export interface OperatorTopbarProps {
  operator: Operator;
  view: OpView;
  now: number;
  lastUpdated: number | null;
  hasData: boolean;
  errored: boolean;
  refreshing: boolean;
  onRefresh: () => void;
}

/**
 * Sticky top bar: warm greeting (Overview) or contextual page title, today's
 * date in South Africa (SAST), live-refresh pill using lastUpdated + useNow, refresh button.
 */
export default function OperatorTopbar({
  operator,
  view,
  now,
  lastUpdated,
  hasData,
  errored,
  refreshing,
  onRefresh,
}: OperatorTopbarProps) {
  const title = view === "overview" ? `${greetingFor(now)}, ${operator.short_name}` : VIEW_COPY[view].title;
  const subtitle = view === "overview" ? OVERVIEW_SUBTITLE : VIEW_COPY[view].subtitle;
  const state: "live" | "paused" | "offline" = errored ? (hasData ? "paused" : "offline") : "live";

  return (
    <header className="op-topbar">
      <div className="op-topbar__titles">
        <div className="op-topbar__eyebrow">
          <span className="op-topbar__dot" style={{ background: operator.color }} aria-hidden="true" />
          <span>{operator.name}</span>
          <span className="op-topbar__sep" aria-hidden="true">
            ·
          </span>
          <span>{operator.operating_area}</span>
        </div>
        <h1 className="op-topbar__title">{title}</h1>
        <p className="op-topbar__sub">{subtitle}</p>
      </div>

      <div className="op-topbar__meta">
        <span className="op-topbar__date" title="Today in South Africa (SAST)">
          <CalendarDays size={15} aria-hidden="true" />
          <span>{sastDateLabel(now)}</span>
        </span>

        <span
          className={`op-live ${state === "paused" ? "op-live--paused" : ""} ${state === "offline" ? "op-live--offline" : ""}`.trim()}
          title="This dashboard refreshes every 3 seconds while this tab is visible."
        >
          {state === "live" ? (
            <>
              <LiveDot />
              <span className="op-live__label">Live</span>
            </>
          ) : state === "paused" ? (
            <>
              <PauseCircle size={14} aria-hidden="true" />
              <span className="op-live__label">Live updates paused</span>
            </>
          ) : (
            <>
              <CloudOff size={14} aria-hidden="true" />
              <span className="op-live__label">Can't reach the live feed</span>
            </>
          )}
          <span className="op-live__sep" aria-hidden="true" />
          <span className="op-live__updated">{state === "offline" ? "Retrying…" : updatedLabel(lastUpdated, now)}</span>
        </span>

        <button
          type="button"
          className="op-iconbtn op-refresh"
          onClick={onRefresh}
          disabled={refreshing}
          aria-label={refreshing ? "Refreshing dashboard" : "Refresh dashboard now"}
          title="Refresh now"
        >
          <RefreshCw size={17} className={refreshing ? "is-spinning" : ""} aria-hidden="true" />
        </button>
      </div>
    </header>
  );
}
