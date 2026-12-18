import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import {
  CheckCircle2,
  CircleAlert,
  CloudOff,
  EyeOff,
  KeyRound,
  Power,
  Radio,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import { Button, ErrorState } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import { useDocumentTitle, useNow, usePolling } from "../../lib/hooks";
import type {
  Ad,
  AdminOperatorSummary,
  AdminOverview,
  Region,
  RegionStatus,
  Report,
} from "../../lib/types";
import AdminAdModal from "./AdminAdModal";
import AdminAds from "./AdminAds";
import AdminOperatorModal from "./AdminOperatorModal";
import AdminOperators from "./AdminOperators";
import AdminOverviewView from "./AdminOverview";
import AdminRegions from "./AdminRegions";
import AdminReports from "./AdminReports";
import AdminResolveModal from "./AdminResolveModal";
import AdminSidebar from "./AdminSidebar";
import AdminSkeleton from "./AdminSkeleton";
import AdminTopbar from "./AdminTopbar";
import {
  DEFAULT_OPERATOR_COLOR,
  VIEW_COPY,
  countLabel,
  isAdminView,
  regionCounts,
  updatedLabel,
  type AdminView,
  type ToastTone,
} from "./adminMeta";
import { AdminModal, AdminSecret, ConfirmDialog, OperatorTile } from "./adminUi";

export interface AdminWorkspaceProps {
  onSessionLost: (message?: string) => void;
  onSignedOut: () => void;
}

type ConfirmState =
  | { kind: "suspend"; operator: AdminOperatorSummary }
  | { kind: "activate"; operator: AdminOperatorSummary }
  | { kind: "rotate"; operator: AdminOperatorSummary }
  | { kind: "delete-ad"; ad: Ad }
  | { kind: "region"; region: Region; next: RegionStatus };

const SESSION_LOST_MESSAGE = "Your owner session has ended. Sign in again to continue.";
const TOAST_MS = 4600;

/**
 * The signed-in owner console: shell (sidebar + topbar), 3s overview polling,
 * lazily loaded ads + reports lists, and every mutation/modal flow in one place.
 */
export default function AdminWorkspace({ onSessionLost, onSignedOut }: AdminWorkspaceProps) {
  /* ---------------- routing + live data ---------------- */
  const [searchParams, setSearchParams] = useSearchParams();
  const rawView = searchParams.get("view");
  const view: AdminView = isAdminView(rawView) ? rawView : "overview";

  const setView = useCallback(
    (next: AdminView) => {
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

  const { data, error, loading, lastUpdated, refresh } = usePolling<AdminOverview>(
    () => api.getAdminOverview(),
    3000
  );
  const now = useNow(1000);

  useDocumentTitle(VIEW_COPY[view].docTitle);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [view]);

  /* ---------------- toasts ---------------- */
  const [toast, setToast] = useState<{ message: string; tone: ToastTone } | null>(null);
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
    toastTimer.current = window.setTimeout(() => setToast(null), tone === "error" ? 6200 : TOAST_MS);
  }, []);

  /* ---------------- session expiry ---------------- */
  const lostRef = useRef(false);
  const handleSessionLost = useCallback(() => {
    if (lostRef.current) return;
    lostRef.current = true;
    onSessionLost(SESSION_LOST_MESSAGE);
  }, [onSessionLost]);

  useEffect(() => {
    if (error && isAuthError(error as ApiError)) handleSessionLost();
  }, [error, handleSessionLost]);

  /* ---------------- ads + reports (loaded when their view opens) ---------------- */
  const [ads, setAds] = useState<Ad[] | null>(null);
  const [adsLoading, setAdsLoading] = useState(true);
  const [adsError, setAdsError] = useState<string | null>(null);
  const [reports, setReports] = useState<Report[] | null>(null);
  const [reportsLoading, setReportsLoading] = useState(true);
  const [reportsError, setReportsError] = useState<string | null>(null);

  const loadAds = useCallback(async () => {
    setAdsLoading(true);
    try {
      const response = await api.getAdminAds();
      setAds(response.ads ?? []);
      setAdsError(null);
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        handleSessionLost();
        return;
      }
      setAdsError(caught instanceof ApiError ? caught.message : "We couldn't load the ads.");
    } finally {
      setAdsLoading(false);
    }
  }, [handleSessionLost]);

  const loadReports = useCallback(async () => {
    setReportsLoading(true);
    try {
      const response = await api.getAdminReports("all");
      setReports(response.reports ?? []);
      setReportsError(null);
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        handleSessionLost();
        return;
      }
      setReportsError(caught instanceof ApiError ? caught.message : "We couldn't load the reports.");
    } finally {
      setReportsLoading(false);
    }
  }, [handleSessionLost]);

  useEffect(() => {
    if (view === "ads") void loadAds();
    if (view === "reports") void loadReports();
  }, [view, loadAds, loadReports]);

  /* ---------------- manual refresh ---------------- */
  const [refreshing, setRefreshing] = useState(false);
  const handleRefresh = useCallback(async () => {
    if (refreshing) return;
    setRefreshing(true);
    try {
      const [overview] = await Promise.all([
        refresh(),
        view === "ads" ? loadAds() : Promise.resolve(),
        view === "reports" ? loadReports() : Promise.resolve(),
      ]);
      if (!overview && !isAuthError(error as ApiError | null)) {
        showToast("Couldn't refresh — showing the last update. Retrying automatically.", "error");
      }
    } finally {
      setRefreshing(false);
    }
  }, [refreshing, refresh, view, loadAds, loadReports, showToast, error]);

  /* ---------------- sign out ---------------- */
  const [signingOut, setSigningOut] = useState(false);
  const handleSignOut = useCallback(async () => {
    if (signingOut) return;
    setSigningOut(true);
    try {
      await api.logout("admin");
    } finally {
      onSignedOut();
    }
  }, [signingOut, onSignedOut]);

  /* ---------------- modal / confirm state ---------------- */
  const [onboardOpen, setOnboardOpen] = useState(false);
  const [adModalOpen, setAdModalOpen] = useState(false);
  const [confirm, setConfirm] = useState<ConfirmState | null>(null);
  const [confirmBusy, setConfirmBusy] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [rotated, setRotated] = useState<{ name: string; code: string } | null>(null);
  const [resolveTarget, setResolveTarget] = useState<Report | null>(null);
  const [busyAdId, setBusyAdId] = useState<string | null>(null);

  const openConfirm = useCallback((next: ConfirmState) => {
    setConfirmError(null);
    setConfirmBusy(false);
    setConfirm(next);
  }, []);

  const handleToggleOperator = useCallback(
    (operator: AdminOperatorSummary) => {
      openConfirm(operator.status === "suspended" ? { kind: "activate", operator } : { kind: "suspend", operator });
    },
    [openConfirm]
  );
  const handleRotateCode = useCallback(
    (operator: AdminOperatorSummary) => openConfirm({ kind: "rotate", operator }),
    [openConfirm]
  );
  const handleDeleteAd = useCallback((ad: Ad) => openConfirm({ kind: "delete-ad", ad }), [openConfirm]);
  const handleToggleRegion = useCallback(
    (region: Region, next: RegionStatus) => openConfirm({ kind: "region", region, next }),
    [openConfirm]
  );
  const handleResolve = useCallback((report: Report) => setResolveTarget(report), []);

  const handleConfirm = useCallback(async () => {
    if (!confirm || confirmBusy) return;
    setConfirmBusy(true);
    setConfirmError(null);
    try {
      if (confirm.kind === "suspend") {
        const response = await api.suspendOperator(confirm.operator.id);
        await refresh();
        setConfirm(null);
        showToast(`${response.operator.name} suspended — hidden from riders and sign-in is blocked.`);
      } else if (confirm.kind === "activate") {
        const response = await api.activateOperator(confirm.operator.id);
        await refresh();
        setConfirm(null);
        showToast(
          response.operator.live
            ? `${response.operator.name} is active again — back in the app for riders.`
            : `${response.operator.name} is active again — still hidden until ${response.operator.province} goes live.`
        );
      } else if (confirm.kind === "rotate") {
        const response = await api.rotateOperatorCode(confirm.operator.id);
        await refresh();
        setConfirm(null);
        setRotated({ name: response.operator.name, code: response.operator.access_code });
        showToast(`New access code generated for ${response.operator.name}.`);
      } else if (confirm.kind === "delete-ad") {
        const adTitle = confirm.ad.title;
        await api.deleteAdminAd(confirm.ad.id);
        await Promise.all([loadAds(), refresh()]);
        setConfirm(null);
        showToast(`Ad deleted — “${adTitle}” is gone from the admin list.`);
      } else if (confirm.kind === "region") {
        const { region, next } = confirm;
        const response = await api.updateAdminRegion(region.id, next);
        await refresh();
        setConfirm(null);
        showToast(
          next === "live"
            ? `${response.region.name} is now live — riders there can use TransitHub.`
            : `${response.region.name} is now coming soon — its operators are hidden from riders.`
        );
      }
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        handleSessionLost();
        return;
      }
      setConfirmError(caught instanceof ApiError ? caught.message : "Something went wrong. Please try again.");
    } finally {
      setConfirmBusy(false);
    }
  }, [confirm, confirmBusy, handleSessionLost, loadAds, refresh, showToast]);

  /* ---------------- ad pause/activate + create ---------------- */
  const handleToggleAd = useCallback(
    async (ad: Ad) => {
      if (busyAdId) return;
      const nextStatus = ad.status === "active" ? "paused" : "active";
      setBusyAdId(ad.id);
      try {
        const response = await api.updateAdminAd(ad.id, { status: nextStatus });
        await Promise.all([loadAds(), refresh()]);
        const updated = response.ad;
        const nowMs = Date.now();
        const ended = Boolean(updated.ends_at && Date.parse(updated.ends_at) <= nowMs);
        const scheduled = Boolean(updated.starts_at && Date.parse(updated.starts_at) > nowMs);
        if (nextStatus === "paused") {
          showToast(`Ad paused — “${updated.title}” is off passenger Home.`);
        } else if (ended) {
          showToast(`“${updated.title}” is set to active, but its end date has passed — it won't show on Home.`, "error");
        } else if (scheduled) {
          showToast(`Ad activated — “${updated.title}” will appear on Home when its start time arrives.`);
        } else {
          showToast(`Ad activated — “${updated.title}” is live in Sponsored on passenger Home.`);
        }
      } catch (caught) {
        if (isAuthError(caught as ApiError)) {
          handleSessionLost();
          return;
        }
        showToast(caught instanceof ApiError ? caught.message : "We couldn't update that ad. Please try again.", "error");
      } finally {
        setBusyAdId(null);
      }
    },
    [busyAdId, handleSessionLost, loadAds, refresh, showToast]
  );

  const handleAdCreated = useCallback(
    async (ad: Ad) => {
      setAdModalOpen(false);
      await Promise.all([loadAds(), refresh()]);
      const nowMs = Date.now();
      if (ad.ends_at && Date.parse(ad.ends_at) <= nowMs) {
        showToast("Ad saved, but its end time has already passed — it won't appear on Home.", "error");
      } else if (ad.starts_at && Date.parse(ad.starts_at) > nowMs) {
        showToast("Ad scheduled — it'll appear in Sponsored on passenger Home when it starts.");
      } else {
        showToast("Ad published — live in Sponsored on passenger home.");
      }
    },
    [loadAds, refresh, showToast]
  );

  /* ---------------- onboarding + reports ---------------- */
  const handleOnboarded = useCallback(
    async (operator: AdminOperatorSummary) => {
      await refresh();
      showToast(`${operator.name} onboarded — share the access code to get them started.`);
    },
    [refresh, showToast]
  );

  const handleResolved = useCallback(
    async (updated: Report) => {
      setReports((previous) => (previous ? previous.map((item) => (item.id === updated.id ? updated : item)) : previous));
      setResolveTarget(null);
      showToast(`Report ${updated.reference} resolved — the operator can see the resolution note.`);
      await Promise.all([refresh(), loadReports()]);
    },
    [loadReports, refresh, showToast]
  );

  const handleAlreadyResolved = useCallback(async () => {
    setResolveTarget(null);
    await Promise.all([refresh(), loadReports()]);
    showToast("That report was already resolved — the list is up to date.", "error");
  }, [loadReports, refresh, showToast]);

  const goToOperatorsFromModal = useCallback(() => {
    setOnboardOpen(false);
    setView("operators");
  }, [setView]);
  const goToRegionsFromModal = useCallback(() => {
    setOnboardOpen(false);
    setView("regions");
  }, [setView]);

  /* ---------------- confirm dialog config ---------------- */
  let confirmNode: ReactNode = null;
  if (confirm) {
    const cancel = () => {
      if (!confirmBusy) {
        setConfirm(null);
        setConfirmError(null);
      }
    };
    const common = {
      busy: confirmBusy,
      error: confirmError,
      onCancel: cancel,
      onConfirm: () => void handleConfirm(),
    };
    if (confirm.kind === "suspend") {
      const op = confirm.operator;
      confirmNode = (
        <ConfirmDialog
          {...common}
          title={`Suspend ${op.name}?`}
          tone="danger"
          icon={<ShieldAlert size={19} aria-hidden="true" />}
          confirmLabel="Suspend operator"
          message={
            <>
              Riders will no longer see their routes or buses and their team can&apos;t sign in until you reactivate
              them.
            </>
          }
        >
          <div className="admin-confirm__facts">
            <div>
              <span>Operator</span>
              <strong>{op.name}</strong>
            </div>
            <div>
              <span>Right now</span>
              <strong>
                {op.live
                  ? `Live · ${countLabel(op.routes_count, "route")}, ${countLabel(op.buses_count, "bus", "buses")}`
                  : `Hidden · ${op.province} coming soon`}
              </strong>
            </div>
            <div>
              <span>When suspended</span>
              <strong>Hidden from riders · sign-in blocked · active sessions ended</strong>
            </div>
          </div>
        </ConfirmDialog>
      );
    } else if (confirm.kind === "activate") {
      const op = confirm.operator;
      const provinceLive = (data?.regions ?? []).some(
        (region) => region.name === op.province && region.status === "live"
      );
      confirmNode = (
        <ConfirmDialog
          {...common}
          title={`Reactivate ${op.name}?`}
          tone="primary"
          icon={<Power size={19} aria-hidden="true" />}
          confirmLabel="Activate operator"
          message={
            <>
              Their routes and buses will appear in the app again, and their team can sign in with their access code.
            </>
          }
        >
          <div className="admin-confirm__facts">
            <div>
              <span>Operator</span>
              <strong>{op.name}</strong>
            </div>
            <div>
              <span>After activating</span>
              <strong>
                {provinceLive
                  ? `Live to riders in ${op.province} · ${countLabel(op.routes_count, "route")}`
                  : `Still hidden — ${op.province} is coming soon`}
              </strong>
            </div>
          </div>
          {!provinceLive && (
            <div className="notice notice--amber" role="note">
              <EyeOff size={16} aria-hidden="true" />
              <div>
                <strong>{op.province} is coming soon.</strong> {op.name} will be active and able to sign in, but will
                stay hidden from riders until you switch the province live in Regions.
              </div>
            </div>
          )}
        </ConfirmDialog>
      );
    } else if (confirm.kind === "rotate") {
      const op = confirm.operator;
      confirmNode = (
        <ConfirmDialog
          {...common}
          title="Generate a new access code?"
          tone="amber"
          icon={<KeyRound size={19} aria-hidden="true" />}
          confirmLabel="Generate new code"
          message={
            <>
              The old code will stop working immediately, and anyone signed in with it will be signed out. You&apos;ll
              see the new code once it&apos;s generated — share it with {op.name}.
            </>
          }
        >
          <div className="admin-confirm__facts">
            <div>
              <span>Operator</span>
              <strong>{op.name}</strong>
            </div>
            <div>
              <span>Old code</span>
              <strong>Stops working immediately</strong>
            </div>
            <div>
              <span>Sessions</span>
              <strong>The company&apos;s signed-in team is signed out</strong>
            </div>
          </div>
        </ConfirmDialog>
      );
    } else if (confirm.kind === "delete-ad") {
      const ad = confirm.ad;
      confirmNode = (
        <ConfirmDialog
          {...common}
          title={`Delete “${ad.title}”?`}
          tone="danger"
          icon={<Trash2 size={19} aria-hidden="true" />}
          confirmLabel="Delete ad"
          message={
            <>
              This removes the ad from the admin list for good. Riders won&apos;t see it in Sponsored on passenger Home
              any more.
            </>
          }
        >
          <div className="admin-confirm__facts">
            <div>
              <span>Advertiser</span>
              <strong>{ad.advertiser}</strong>
            </div>
            <div>
              <span>Clicks so far</span>
              <strong>{ad.click_count}</strong>
            </div>
            <div>
              <span>CTA link</span>
              <strong className="admin-confirm__url">{ad.cta_url}</strong>
            </div>
          </div>
        </ConfirmDialog>
      );
    } else if (confirm.kind === "region") {
      const { region, next } = confirm;
      const counts = regionCounts(region.name, data?.operators ?? []);
      const activeRoutes = (data?.operators ?? [])
        .filter((op) => op.province === region.name && op.status === "active")
        .reduce((sum, op) => sum + (Number(op.routes_count) || 0), 0);
      if (next === "coming_soon") {
        confirmNode = (
          <ConfirmDialog
            {...common}
            title={`Hide ${region.name} from riders?`}
            tone="danger"
            icon={<EyeOff size={19} aria-hidden="true" />}
            confirmLabel="Set coming soon"
            message={
              counts.operators > 0 ? (
                <>
                  <strong>{region.name}</strong> will show as Coming soon. Its{" "}
                  {countLabel(counts.operators, "operator")} will disappear from the passenger app until you switch it
                  back — routes, buses and alerts will be hidden from riders. Their team can still sign in.
                </>
              ) : (
                <>
                  <strong>{region.name}</strong> will show as Coming soon. There are no operators in this province
                  yet, so nothing visible changes for riders today.
                </>
              )
            }
          >
            <div className="admin-confirm__facts">
              <div>
                <span>Province</span>
                <strong>{region.name}</strong>
              </div>
              <div>
                <span>Operators hidden</span>
                <strong>{countLabel(counts.operators, "operator")}</strong>
              </div>
              <div>
                <span>Routes hidden</span>
                <strong>{countLabel(counts.routes, "route")}</strong>
              </div>
            </div>
            {region.name === "Limpopo" && (
              <div className="notice notice--amber" role="note">
                <ShieldAlert size={16} aria-hidden="true" />
                <div>
                  <strong>Limpopo is the launch region.</strong> Hiding it leaves riders with no live network at all.
                  Keep it live for demos.
                </div>
              </div>
            )}
          </ConfirmDialog>
        );
      } else if (counts.activeOperators === 0) {
        confirmNode = (
          <ConfirmDialog
            {...common}
            title={`Make ${region.name} live with no operators?`}
            tone="primary"
            icon={<Radio size={19} aria-hidden="true" />}
            confirmLabel="Make live"
            message={
              <>
                No active operators in <strong>{region.name}</strong> yet — riders will see an empty network until you
                onboard one in this province.
              </>
            }
          >
            <div className="admin-confirm__facts">
              <div>
                <span>Province</span>
                <strong>{region.name}</strong>
              </div>
              <div>
                <span>Active operators</span>
                <strong>0</strong>
              </div>
              <div>
                <span>Rider experience</span>
                <strong>Empty network — “Live now” on passenger Home, but no routes or buses</strong>
              </div>
            </div>
          </ConfirmDialog>
        );
      } else {
        confirmNode = (
          <ConfirmDialog
            {...common}
            title={`Make ${region.name} live?`}
            tone="primary"
            icon={<Radio size={19} aria-hidden="true" />}
            confirmLabel="Make live"
            message={
              <>
                Riders in <strong>{region.name}</strong> will start seeing{" "}
                {countLabel(counts.activeOperators, "active operator")} and {countLabel(activeRoutes, "route")} straight
                away. Operators in this province will appear in the passenger app.
              </>
            }
          >
            <div className="admin-confirm__facts">
              <div>
                <span>Province</span>
                <strong>{region.name}</strong>
              </div>
              <div>
                <span>Operators going live</span>
                <strong>{countLabel(counts.activeOperators, "operator")}</strong>
              </div>
              <div>
                <span>Routes going live</span>
                <strong>{countLabel(activeRoutes, "route")}</strong>
              </div>
            </div>
          </ConfirmDialog>
        );
      }
    }
  }

  /* ---------------- view content ---------------- */
  let content: ReactNode;
  if (!data) {
    content = loading ? (
      <AdminSkeleton />
    ) : (
      <section className="admin-panel admin-fatal">
        <ErrorState
          title="We couldn't load the owner console"
          message={error?.message || "The platform overview is unavailable right now. Check the API is running and try again."}
          onRetry={() => void handleRefresh()}
        />
        <p className="admin-fatal__hint">
          If this keeps happening, check that the TransitHub API is running on this machine, then refresh again.
        </p>
      </section>
    );
  } else if (view === "operators") {
    content = (
      <AdminOperators
        overview={data}
        onOnboard={() => setOnboardOpen(true)}
        onToggleOperator={handleToggleOperator}
        onRotateCode={handleRotateCode}
        onNavigate={setView}
        showToast={showToast}
      />
    );
  } else if (view === "ads") {
    content = (
      <AdminAds
        ads={ads}
        loading={adsLoading}
        error={adsError}
        now={now}
        busyAdId={busyAdId}
        onNewAd={() => setAdModalOpen(true)}
        onRetry={() => void loadAds()}
        onToggleStatus={(ad) => void handleToggleAd(ad)}
        onDelete={handleDeleteAd}
      />
    );
  } else if (view === "regions") {
    content = (
      <AdminRegions regions={data.regions ?? []} operators={data.operators ?? []} onToggle={handleToggleRegion} />
    );
  } else if (view === "reports") {
    content = (
      <AdminReports
        reports={reports}
        loading={reportsLoading}
        error={reportsError}
        now={now}
        onRetry={() => void loadReports()}
        onResolve={handleResolve}
      />
    );
  } else {
    content = (
      <AdminOverviewView
        data={data}
        now={now}
        onNavigate={setView}
        onOnboard={() => setOnboardOpen(true)}
        onNewAd={() => setAdModalOpen(true)}
        onToggleOperator={handleToggleOperator}
        showToast={showToast}
      />
    );
  }

  const rotatedOperator = rotated ? (data?.operators ?? []).find((op) => op.name === rotated.name) : undefined;
  const staleSince = lastUpdated ? updatedLabel(lastUpdated, now).replace(/^Updated /, "") : null;

  return (
    <div className="admin-viewport">
      <a className="admin-skip" href="#admin-main">
        Skip to main content
      </a>

      <div className="admin-shell">
        <AdminSidebar
          view={view}
          onNavigate={setView}
          openReports={data?.kpis.open_reports ?? 0}
          operatorsTotal={data?.kpis.operators_total ?? 0}
          liveRegions={data?.kpis.live_regions ?? 0}
          regionTotal={data?.regions?.length || 9}
          signingOut={signingOut}
          onSignOut={() => void handleSignOut()}
        />

        <div className="admin-main">
          <AdminTopbar
            view={view}
            now={now}
            lastUpdated={lastUpdated}
            hasData={Boolean(data)}
            errored={Boolean(error)}
            refreshing={refreshing}
            onRefresh={() => void handleRefresh()}
          />

          <main className="admin-content" id="admin-main" tabIndex={-1}>
            {data && error && (
              <div className="admin-stale" role="status">
                <CloudOff size={17} aria-hidden="true" />
                <div>
                  <strong>Live updates paused.</strong> We couldn&apos;t reach the API, so you&apos;re seeing the last
                  good data{staleSince ? ` (${staleSince})` : ""}. Retrying automatically every 3 seconds.
                </div>
              </div>
            )}
            <div className="admin-viewwrap" key={view}>
              {content}
            </div>
          </main>
        </div>
      </div>

      {onboardOpen && (
        <AdminOperatorModal
          regions={data?.regions ?? []}
          onClose={() => setOnboardOpen(false)}
          onOnboarded={handleOnboarded}
          onGoToOperators={goToOperatorsFromModal}
          onGoToRegions={goToRegionsFromModal}
          onSessionLost={handleSessionLost}
          showToast={showToast}
        />
      )}

      {adModalOpen && (
        <AdminAdModal
          onClose={() => setAdModalOpen(false)}
          onCreated={handleAdCreated}
          onSessionLost={handleSessionLost}
        />
      )}

      {confirmNode}

      {rotated && (
        <AdminModal
          open
          title="New access code"
          subtitle={`The old code stopped working immediately. Share the new one with ${rotated.name}.`}
          icon={<KeyRound size={19} aria-hidden="true" />}
          size="sm"
          onClose={() => setRotated(null)}
          footer={
            <div className="admin-modal__actions">
              <Button variant="primary" onClick={() => setRotated(null)} data-autofocus="">
                Done
              </Button>
            </div>
          }
        >
          <div className="admin-rotated">
            <div className="admin-rotated__op">
              <OperatorTile
                name={rotated.name}
                color={rotatedOperator?.color ?? DEFAULT_OPERATOR_COLOR}
                size="md"
              />
              <div>
                <strong>{rotated.name}</strong>
                <span>Access code rotated</span>
              </div>
            </div>
            <AdminSecret code={rotated.code} name={rotated.name} showToast={showToast} />
            <p className="help">
              The new code is also shown in the Operators list. Anyone signed in with the old code has been signed out.
            </p>
            <div className="notice notice--amber" role="note">
              <ShieldAlert size={16} aria-hidden="true" />
              <div>Share this code privately with {rotated.name}. Rotate it again if it ever leaks.</div>
            </div>
          </div>
        </AdminModal>
      )}

      {resolveTarget && (
        <AdminResolveModal
          report={resolveTarget}
          onClose={() => setResolveTarget(null)}
          onResolved={handleResolved}
          onAlreadyResolved={handleAlreadyResolved}
          onSessionLost={handleSessionLost}
        />
      )}

      <div
        className={`admin-toast ${toast ? "is-visible" : ""} ${toast?.tone === "error" ? "admin-toast--error" : ""}`.trim()}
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
