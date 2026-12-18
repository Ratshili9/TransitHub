import { CalendarDays, CloudOff, LoaderCircle, PauseCircle, RefreshCw, ShieldCheck } from "lucide-react";
import { LiveDot } from "../../components/ui";
import { VIEW_COPY, sastDateLabel, updatedLabel, type AdminView } from "./adminMeta";

export interface AdminTopbarProps {
  view: AdminView;
  now: number;
  lastUpdated: number | null;
  hasData: boolean;
  errored: boolean;
  refreshing: boolean;
  onRefresh: () => void;
}

type LiveState = "live" | "paused" | "offline" | "connecting";

/** Sticky console top bar: view title/subtitle, SAST date, live indicator + refresh. */
export default function AdminTopbar({
  view,
  now,
  lastUpdated,
  hasData,
  errored,
  refreshing,
  onRefresh,
}: AdminTopbarProps) {
  const copy = VIEW_COPY[view];
  const state: LiveState = errored ? (hasData ? "paused" : "offline") : hasData ? "live" : "connecting";
  const updated =
    state === "connecting"
      ? "Loading the network…"
      : state === "offline"
        ? "Retrying…"
        : updatedLabel(lastUpdated, now);

  return (
    <header className="admin-topbar">
      <div className="admin-topbar__titles">
        <span className="admin-topbar__kicker">
          <ShieldCheck size={13} aria-hidden="true" /> Owner console
        </span>
        <h1 className="admin-topbar__title">{copy.title}</h1>
        <p className="admin-topbar__sub">{copy.subtitle}</p>
      </div>

      <div className="admin-topbar__meta">
        <span className="admin-topbar__date" title="Today in South Africa (SAST)">
          <CalendarDays size={15} aria-hidden="true" />
          <span>{sastDateLabel(now)}</span>
        </span>

        <span
          className={`admin-live admin-live--${state}`}
          title="This console refreshes every 3 seconds while this tab is visible."
          role="status"
          aria-live="polite"
        >
          {state === "live" && (
            <>
              <LiveDot />
              <span className="admin-live__label">Live</span>
            </>
          )}
          {state === "paused" && (
            <>
              <PauseCircle size={15} aria-hidden="true" />
              <span className="admin-live__label">Updates paused</span>
            </>
          )}
          {state === "offline" && (
            <>
              <CloudOff size={15} aria-hidden="true" />
              <span className="admin-live__label">Can&apos;t reach the live feed</span>
            </>
          )}
          {state === "connecting" && (
            <>
              <LoaderCircle size={15} className="admin-spin" aria-hidden="true" />
              <span className="admin-live__label">Connecting</span>
            </>
          )}
          <span className="admin-live__sep" aria-hidden="true" />
          <span className="admin-live__updated">{updated}</span>
        </span>

        <button
          type="button"
          className="admin-iconbtn admin-refresh"
          onClick={onRefresh}
          disabled={refreshing}
          aria-label={refreshing ? "Refreshing console data" : "Refresh console data now"}
          title="Refresh now"
        >
          <RefreshCw size={17} className={refreshing ? "admin-spin" : ""} aria-hidden="true" />
        </button>
      </div>
    </header>
  );
}
