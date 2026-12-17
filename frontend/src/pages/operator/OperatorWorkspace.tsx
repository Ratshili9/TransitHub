import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, CircleAlert, Megaphone } from "lucide-react";
import { ErrorState } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { useDocumentTitle, useNow, usePolling } from "../../lib/hooks";
import type { Operator, OperatorOverview, ServiceAlert } from "../../lib/types";
import AlertsView from "./AlertsView";
import AlertComposer from "./AlertComposer";
import FleetView from "./FleetView";
import OpModal from "./OpModal";
import OperatorSkeleton from "./OperatorSkeleton";
import OperatorTopbar from "./OperatorTopbar";
import { OperatorMobileBar, OperatorSidebar, PilotFooter } from "./OperatorSidebar";
import OverviewView from "./OverviewView";
import RoutesView from "./RoutesView";
import { FALLBACK_OPERATORS, VIEW_COPY, isOpView, type OpView } from "./operatorMeta";

export interface OperatorWorkspaceProps {
  operatorId: string;
  operators: Operator[];
  onSwitchOperator: (operatorId: string) => void;
}

type ToastTone = "success" | "error";

/**
 * One operator's live dashboard. Remounted with key={operatorId} on switch so
 * polling state, optimistic alert hides, modal and toast all reset cleanly and
 * the first load shows a skeleton instead of the previous operator's numbers.
 */
export default function OperatorWorkspace({ operatorId, operators, onSwitchOperator }: OperatorWorkspaceProps) {
  const [searchParams, setSearchParams] = useSearchParams();
  const rawView = searchParams.get("view");
  const view: OpView = isOpView(rawView) ? rawView : "overview";

  const setView = useCallback(
    (next: OpView) => {
      setSearchParams(
        (previous) => {
          const params = new URLSearchParams(previous);
          if (next === "overview") params.delete("view");
          else params.set("view", next);
          return params;
        },
        { replace: true }
      );
    },
    [setSearchParams]
  );

  const { data, error, loading, lastUpdated, refresh } = usePolling<OperatorOverview>(
    () => api.getOperatorOverview(operatorId),
    3000
  );
  const now = useNow(1000);

  const [resolvedIds, setResolvedIds] = useState<string[]>([]);
  const [resolvingId, setResolvingId] = useState<string | null>(null);
  const [composerOpen, setComposerOpen] = useState(false);
  const [composerBusy, setComposerBusy] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [toast, setToast] = useState<{ message: string; tone: ToastTone } | null>(null);

  const resolvingRef = useRef<Set<string>>(new Set());
  const toastTimer = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (toastTimer.current) window.clearTimeout(toastTimer.current);
    },
    []
  );

  const showToast = useCallback((message: string, tone: ToastTone = "success") => {
    if (toastTimer.current) window.clearTimeout(toastTimer.current);
    setToast({ message, tone });
    toastTimer.current = window.setTimeout(() => setToast(null), 4800);
  }, []);

  const fallbackOperator =
    operators.find((op) => op.id === operatorId) ??
    FALLBACK_OPERATORS.find((op) => op.id === operatorId) ??
    FALLBACK_OPERATORS[0];
  const operator = data?.operator ?? fallbackOperator;

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [view]);

  const opName = operator.short_name;
  useDocumentTitle(
    view === "overview" ? `Operator dashboard · ${opName}` : `${VIEW_COPY[view].title} · ${opName} operator`
  );

  /* Alerts hidden optimistically after Resolve; refreshed data makes the hide permanent. */
  const alerts = useMemo(
    () => (data?.alerts ?? []).filter((alert) => !resolvedIds.includes(alert.id)),
    [data, resolvedIds]
  );

  const handleResolve = useCallback(
    async (alertId: string) => {
      if (resolvingRef.current.has(alertId)) return;
      resolvingRef.current.add(alertId);
      setResolvingId(alertId);
      setResolvedIds((previous) => (previous.includes(alertId) ? previous : [...previous, alertId]));
      try {
        await api.resolveAlert(alertId);
        await refresh();
        showToast("Alert resolved — passengers no longer see it.");
      } catch (caught) {
        setResolvedIds((previous) => previous.filter((id) => id !== alertId));
        showToast(
          caught instanceof ApiError ? caught.message : "We couldn't resolve that alert. Please try again.",
          "error"
        );
      } finally {
        resolvingRef.current.delete(alertId);
        setResolvingId((current) => (current === alertId ? null : current));
      }
    },
    [refresh, showToast]
  );

  const handleRefresh = useCallback(async () => {
    if (refreshing) return;
    setRefreshing(true);
    try {
      const result = await refresh();
      if (!result) showToast("Couldn't refresh — still showing the last update. Retrying automatically.", "error");
    } finally {
      setRefreshing(false);
    }
  }, [refresh, refreshing, showToast]);

  const handlePublished = useCallback(
    async (alert: ServiceAlert) => {
      await refresh();
      showToast(
        alert.route_code
          ? `Alert published — live for ${alert.route_code} passengers now.`
          : "Alert published — live on passenger Home and the alerts feed now."
      );
    },
    [refresh, showToast]
  );

  const handleModalPublished = useCallback(
    async (alert: ServiceAlert) => {
      await handlePublished(alert);
      setComposerBusy(false);
      setComposerOpen(false);
    },
    [handlePublished]
  );

  const closeComposer = useCallback(() => {
    if (composerBusy) return;
    setComposerOpen(false);
  }, [composerBusy]);

  const openComposer = useCallback(() => setComposerOpen(true), []);

  let content: ReactNode;
  if (!data) {
    if (loading) {
      content = <OperatorSkeleton />;
    } else {
      content = (
        <section className="op-card op-fatal" aria-labelledby="op-fatal-title">
          <ErrorState
            title="We couldn't load this workspace"
            message={error?.message || "The operator overview is unavailable right now. Check the connection and try again."}
            onRetry={() => void handleRefresh()}
          />
          <p className="op-fatal__hint" id="op-fatal-title">
            {operator.name} · if this keeps happening, check that the demo API is running on this machine.
          </p>
        </section>
      );
    }
  } else if (view === "fleet") {
    content = <FleetView data={data} />;
  } else if (view === "routes") {
    content = <RoutesView data={data} />;
  } else if (view === "alerts") {
    content = (
      <AlertsView
        data={data}
        alerts={alerts}
        now={now}
        resolvingId={resolvingId}
        onResolve={handleResolve}
        onPublished={handlePublished}
      />
    );
  } else {
    content = (
      <OverviewView
        data={data}
        alerts={alerts}
        now={now}
        resolvingId={resolvingId}
        onNavigate={setView}
        onNewAlert={openComposer}
        onResolve={handleResolve}
      />
    );
  }

  return (
    <div
      className="operator-viewport"
      data-operator={operatorId}
      data-view={view}
      style={{ "--op-accent": operator.color } as CSSProperties}
    >
      <a className="op-skip" href="#op-main">
        Skip to dashboard
      </a>

      <div className="op-shell">
        <OperatorSidebar
          operators={operators}
          operatorId={operatorId}
          operator={operator}
          view={view}
          alertCount={alerts.length}
          onSelectView={setView}
          onSelectOperator={onSwitchOperator}
        />
        <OperatorMobileBar
          operators={operators}
          operatorId={operatorId}
          operator={operator}
          view={view}
          alertCount={alerts.length}
          onSelectView={setView}
          onSelectOperator={onSwitchOperator}
        />

        <div className="op-main">
          <OperatorTopbar
            operator={operator}
            view={view}
            now={now}
            lastUpdated={lastUpdated}
            hasData={Boolean(data)}
            errored={Boolean(error)}
            refreshing={refreshing}
            onRefresh={() => void handleRefresh()}
          />

          <main className="op-content" id="op-main" tabIndex={-1}>
            <div className="op-view" key={view}>
              {content}
            </div>
            <PilotFooter className="op-mobilefoot" />
          </main>
        </div>
      </div>

      <OpModal
        open={composerOpen}
        title="New service alert"
        subtitle="Passengers see this immediately on Home, route pages and the alerts feed."
        icon={<Megaphone size={18} />}
        busy={composerBusy}
        onClose={closeComposer}
      >
        <AlertComposer
          operatorId={operatorId}
          operatorName={operator.name}
          routes={data?.routes ?? []}
          variant="modal"
          onPublished={handleModalPublished}
          onCancel={closeComposer}
          onBusyChange={setComposerBusy}
        />
      </OpModal>

      <div
        className={`op-toast ${toast ? "is-visible" : ""} ${toast?.tone === "error" ? "op-toast--error" : ""}`.trim()}
        role="status"
        aria-live="polite"
        aria-atomic="true"
      >
        {toast && (
          <>
            {toast.tone === "error" ? (
              <CircleAlert size={17} aria-hidden="true" />
            ) : (
              <CheckCircle2 size={17} aria-hidden="true" />
            )}
            <span>{toast.message}</span>
          </>
        )}
      </div>
    </div>
  );
}
