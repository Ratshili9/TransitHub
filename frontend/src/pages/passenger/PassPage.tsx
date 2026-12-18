import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowRight,
  Bus,
  BusFront,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  CircleX,
  Clock,
  Flag,
  House,
  Info,
  MapPin,
  QrCode,
  ScanLine,
  TicketX,
  TriangleAlert,
  Undo2,
  WifiOff,
} from "lucide-react";
import { api, ApiError } from "../../lib/api";
import type { LiveTrip, Pass, PassDetailResponse, PassStatus, Report } from "../../lib/types";
import { useDocumentTitle, usePolling } from "../../lib/hooks";
import { useWallet } from "../../lib/wallet";
import {
  formatCredits,
  formatDateShort,
  formatEta,
  formatTime,
  passengerBreakdown,
  passStatusInfo,
  plural,
  routeKindLabel,
} from "../../lib/format";
import {
  BackButton,
  Button,
  Card,
  CrowdingPill,
  EmptyState,
  ErrorState,
  LiveDot,
  Logo,
  RouteBadge,
  Sheet,
  Skeleton,
  Toast,
} from "../../components/ui";
import ReportSheet from "../../components/ReportSheet";
import "./PassPage.css";

/* ------------------------------------------------------------------ */
/* Helpers                                                             */
/* ------------------------------------------------------------------ */

function StatusIcon({ status }: { status: PassStatus }) {
  switch (status) {
    case "active":
      return <BusFront aria-hidden="true" />;
    case "boarded":
      return <Bus aria-hidden="true" />;
    case "completed":
      return <CircleCheck aria-hidden="true" />;
    case "cancelled":
      return <CircleX aria-hidden="true" />;
    case "expired":
      return <Clock aria-hidden="true" />;
    default:
      return null;
  }
}

interface HelperCopy {
  tone: "brand" | "info" | "neutral" | "amber";
  icon: ReactNode;
  title: string;
  text: string;
}

function helperCopy(pass: Pass): HelperCopy {
  switch (pass.status) {
    case "active": {
      const until = pass.valid_until ? formatTime(pass.valid_until) : null;
      return {
        tone: "brand",
        icon: <BusFront size={20} />,
        title: "Waiting for your bus",
        text: `Wait at ${pass.boarding_stop_name} and show this code to the driver when the bus arrives.${
          until ? ` Your pass is valid until ${until}.` : ""
        }`,
      };
    }
    case "boarded":
      return {
        tone: "info",
        icon: <Bus size={20} />,
        title: "You're on board",
        text: `Get off at ${pass.alighting_stop_name}. Keep this pass handy until you reach your stop.`,
      };
    case "completed":
      return {
        tone: "neutral",
        icon: <CircleCheck size={20} />,
        title: "Trip complete",
        text: "Hope it was a smooth ride. This pass has been used and can't be used again.",
      };
    case "cancelled":
      return {
        tone: "neutral",
        icon: <Undo2 size={20} />,
        title: "Cancelled — credits refunded",
        text: `Refunded ${formatCredits(pass.total_credits)} to your wallet. This pass can't be used to board.`,
      };
    case "expired":
    default:
      return {
        tone: "amber",
        icon: <Clock size={20} />,
        title: "This pass expired",
        text: "Passes are valid for 60 minutes after you buy them. If you still need to travel, buy a new pass for your next bus.",
      };
  }
}

function voidStamp(status: PassStatus): string | null {
  if (status === "cancelled") return "CANCELLED";
  if (status === "expired") return "EXPIRED";
  if (status === "completed") return "COMPLETED";
  return null;
}

/**
 * Human context line for the shared ReportSheet, built only from pass/trip data.
 * e.g. "Bus 101 · LP1 · Tebogo Mokoena". When the trip has finished (trip is
 * null) we fall back to the route; when no driver is assigned (driver.id === ""
 * or name "Unassigned") the driver is left out.
 */
function reportContext(pass: Pass, trip: LiveTrip | null): string {
  if (!trip) return `${pass.route_code} · ${pass.route_name}`;
  const head = [trip.bus_label?.trim(), pass.route_code].filter(Boolean).join(" · ");
  const driver = trip.driver;
  const driverName = driver?.name?.trim() ?? "";
  const hasAssignedDriver = Boolean(driver?.id && driverName && driverName.toLowerCase() !== "unassigned");
  return hasAssignedDriver ? `${head} · ${driverName}` : head;
}

function PassSkeleton() {
  return (
    <div aria-busy="true">
      <div className="pass-head">
        <Skeleton width={42} height={42} radius={999} />
        <div className="grow">
          <Skeleton width={80} height={11} />
          <div style={{ height: 8 }} />
          <Skeleton width={160} height={26} radius={8} />
        </div>
      </div>
      <div className="pass-skel">
        <div className="pass-skel__top">
          <div className="row" style={{ justifyContent: "space-between" }}>
            <Skeleton width={120} height={26} radius={8} />
            <Skeleton width={104} height={26} radius={999} />
          </div>
          <div style={{ height: 22 }} />
          <div className="row">
            <Skeleton width={48} height={30} radius={9} />
            <div className="grow">
              <Skeleton width="62%" height={18} />
              <div style={{ height: 7 }} />
              <Skeleton width="42%" height={12} />
            </div>
          </div>
          <div style={{ height: 24 }} />
          <Skeleton width={190} height={12} />
          <div style={{ height: 10 }} />
          <Skeleton height={82} radius={18} />
          <div style={{ height: 12 }} />
          <Skeleton width={150} height={12} />
        </div>
        <div className="pass-skel__stub">
          <div className="row" style={{ gap: 12 }}>
            <div className="grow">
              <Skeleton width="55%" height={11} />
              <div style={{ height: 7 }} />
              <Skeleton width="85%" height={18} />
            </div>
            <Skeleton width={30} height={30} radius={999} />
            <div className="grow">
              <Skeleton width="55%" height={11} />
              <div style={{ height: 7 }} />
              <Skeleton width="85%" height={18} />
            </div>
          </div>
          <div style={{ height: 20 }} />
          <div className="pass-skel__grid">
            <Skeleton height={44} radius={10} />
            <Skeleton height={44} radius={10} />
            <Skeleton height={44} radius={10} />
            <Skeleton height={44} radius={10} />
          </div>
        </div>
      </div>
      <div className="pass-skel__block">
        <Skeleton width={44} height={44} radius={13} />
        <div className="grow">
          <Skeleton width="48%" height={15} />
          <div style={{ height: 8 }} />
          <Skeleton width="92%" height={12} />
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

export default function PassPage() {
  const { passId = "" } = useParams<{ passId: string }>();
  useDocumentTitle("Boarding pass");

  const { setWallet, refresh: refreshWallet } = useWallet();
  const poll = usePolling<PassDetailResponse>(() => api.getPass(passId), 2500, Boolean(passId));
  const data = poll.data;
  const pass = data?.pass ?? null;
  const trip = data?.trip ?? null;
  useDocumentTitle(pass ? `Boarding pass ${pass.reference}` : "Boarding pass");

  const [sheetOpen, setSheetOpen] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [reportOpen, setReportOpen] = useState(false);
  const reportedRef = useRef<string | null>(null);

  /* Keep the header wallet pill and wallet page fresh when a pass is opened. */
  useEffect(() => {
    void refreshWallet();
  }, [refreshWallet]);

  /* Auto-dismiss the refund confirmation toast. */
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 4500);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function openCancel() {
    if (!pass || pass.status !== "active") return;
    setCancelError(null);
    setSheetOpen(true);
  }

  function closeSheet() {
    if (cancelling) return;
    setSheetOpen(false);
    setCancelError(null);
  }

  /* ---- Report a concern (shared ReportSheet, trip-derived) ---- */
  function openReport() {
    reportedRef.current = null;
    setReportOpen(true);
  }

  function closeReport() {
    setReportOpen(false);
    const reference = reportedRef.current;
    if (reference) {
      reportedRef.current = null;
      setToast(`Report ${reference} sent to the operator`);
      setNotice({
        kind: "success",
        text: `Thanks — report ${reference} was sent to ${pass?.operator_name ?? "the operator"} and the TransitHub team.`,
      });
    }
  }

  function handleReported(report: Report) {
    reportedRef.current = report.reference;
  }

  async function confirmCancel() {
    if (!pass || cancelling || pass.status !== "active") return;
    setCancelling(true);
    setCancelError(null);
    try {
      const res = await api.cancelPass(pass.id);
      setWallet(res.wallet);
      setSheetOpen(false);
      setNotice({
        kind: "success",
        text: `Pass cancelled. ${formatCredits(res.pass.total_credits)} refunded to your wallet.`,
      });
      setToast(`Cancelled — ${formatCredits(res.pass.total_credits)} refunded`);
      await poll.refresh();
    } catch (e) {
      const err = e instanceof ApiError ? e : null;
      if (err?.code === "PASS_NOT_CANCELLABLE") {
        setSheetOpen(false);
        setNotice({
          kind: "error",
          text: err.message || "This pass can't be cancelled any more — it's already been boarded or the trip has ended.",
        });
        await poll.refresh();
        await refreshWallet();
      } else if (err?.code === "PASS_NOT_FOUND") {
        setSheetOpen(false);
        setNotice({ kind: "error", text: "We couldn't find that pass on this device any more. It may have been made on another phone." });
        await poll.refresh();
      } else if (err?.code === "NETWORK" || err?.status === 0) {
        setCancelError(
          "We couldn't reach TransitHub to cancel your pass. Check your connection and try again — your pass is still active until the server confirms."
        );
      } else {
        setCancelError(err?.message || "We couldn't cancel this pass right now. Please try again.");
      }
    } finally {
      setCancelling(false);
    }
  }

  /* ---- Loading / error / not found ---- */
  if (!data) {
    const failed = Boolean(poll.error) && !poll.loading;
    if (!failed) {
      return (
        <div className="page page--focused pass-page">
          <PassSkeleton />
        </div>
      );
    }
    const notFound = poll.error instanceof ApiError && (poll.error.status === 404 || poll.error.code === "PASS_NOT_FOUND");
    return (
      <div className="page page--focused pass-page">
        <header className="pass-head">
          <BackButton to="/wallet" label="Back to wallet" />
          <div className="grow">
            <div className="eyebrow">Your ticket</div>
            <h1 className="pass-title">Boarding pass</h1>
          </div>
        </header>
        <Card className="pass-state">
          {notFound ? (
            <EmptyState
              icon={<TicketX size={25} aria-hidden="true" />}
              title="We couldn't find that pass"
              description="This pass isn't in this device's wallet. It may have been bought on another phone, or this device was reset. Your wallet has your passes that belong to this device."
              action={
                <div className="pass-state__actions">
                  <Link to="/wallet" className="btn btn--primary">
                    Go to wallet
                  </Link>
                  <Link to="/" className="btn btn--secondary">
                    Back to home
                  </Link>
                </div>
              }
            />
          ) : (
            <ErrorState
              title="We couldn't load your pass"
              message={poll.error?.message || "Check your connection and try again."}
              onRetry={() => void poll.refresh()}
            />
          )}
        </Card>
      </div>
    );
  }

  if (!pass) {
    return (
      <div className="page page--focused pass-page">
        <PassSkeleton />
      </div>
    );
  }

  const statusInfo = passStatusInfo(pass.status);
  const helper = helperCopy(pass);
  const stamp = voidStamp(pass.status);
  const voided = stamp !== null;
  const showLive = pass.status === "active" || pass.status === "boarded";
  const isActive = pass.status === "active";
  const rebookable = pass.status === "expired" || pass.status === "cancelled";
  const digits = pass.boarding_code.split("");

  return (
    <div className="page page--focused pass-page">
      <header className="pass-head">
        <BackButton fallback="/" label="Go back" />
        <div className="grow">
          <div className="eyebrow">Your ticket</div>
          <h1 className="pass-title">Boarding pass</h1>
        </div>
      </header>

      {poll.error && (
        <div className="pass-reconnect" role="status">
          <WifiOff size={14} aria-hidden="true" />
          <span className="grow">Live updates paused — reconnecting…</span>
          <button type="button" onClick={() => void poll.refresh()}>
            Retry now
          </button>
        </div>
      )}

      {notice && (
        <div
          className={`pass-notice pass-notice--${notice.kind}`}
          role={notice.kind === "error" ? "alert" : "status"}
        >
          {notice.kind === "success" ? <CircleCheck size={17} aria-hidden="true" /> : <CircleAlert size={17} aria-hidden="true" />}
          <span className="grow">{notice.text}</span>
          <button type="button" className="pass-notice__close" onClick={() => setNotice(null)} aria-label="Dismiss message">
            <CircleX size={16} aria-hidden="true" />
          </button>
        </div>
      )}

      {/* ---------- Ticket ---------- */}
      <section className={`pass-ticket pass-ticket--${pass.status}`} aria-label={`Boarding pass for ${pass.route_code} ${pass.route_name}`}>
        <div className="pass-ticket__top">
          <div className="pass-ticket__deco" aria-hidden="true">
            <svg viewBox="0 0 360 250" fill="none" preserveAspectRatio="xMidYMid slice">
              <path
                d="M-30 212 C 40 150, 92 232, 164 170 S 262 62, 400 108"
                stroke="currentColor"
                strokeWidth="2"
                strokeDasharray="2 8"
                strokeLinecap="round"
                opacity="0.42"
              />
              <path
                d="M-20 245 C 70 190, 118 252, 214 192 S 318 96, 420 136"
                stroke="currentColor"
                strokeWidth="12"
                strokeLinecap="round"
                opacity="0.07"
              />
              <circle cx="164" cy="170" r="4.5" fill="currentColor" opacity="0.6" />
              <circle cx="298" cy="82" r="7" fill="var(--amber)" opacity="0.95" />
              <circle cx="298" cy="82" r="13" stroke="var(--amber)" strokeWidth="2" opacity="0.35" />
            </svg>
          </div>

          <div className="pass-ticket__brandrow">
            <Logo light size={28} to={null} />
            <span className={`pass-status pass-status--${statusInfo.tone}`}>
              <StatusIcon status={pass.status} />
              {statusInfo.label}
            </span>
          </div>

          <div className="pass-ticket__route">
            <RouteBadge code={pass.route_code} color={pass.route_color} />
            <div className="grow">
              <div className="pass-ticket__route-name">{pass.route_name}</div>
              <div className="pass-ticket__operator">
                {pass.operator_name} · {routeKindLabel(pass.route_kind)}
              </div>
            </div>
          </div>

          <div className="pass-code">
            <div className="pass-code__label">
              <ScanLine size={14} aria-hidden="true" />
              <span>Show this code to the driver</span>
            </div>
            <div className="pass-code__display">
              <div
                className="pass-code__panel"
                role="img"
                aria-label={`Boarding code ${digits.join(" ")}`}
              >
                {digits.map((d, i) => (
                  <span className="pass-code__digit" key={`${d}-${i}`} aria-hidden="true">
                    {d}
                  </span>
                ))}
              </div>
              {stamp && (
                <span className="pass-code__stamp" aria-hidden="true">
                  {stamp}
                </span>
              )}
            </div>
          </div>

          <div className="pass-ticket__ref">
            <span>
              Ref <span className="mono pass-ticket__ref-code">{pass.reference}</span>
            </span>
            <span className="pass-ticket__ref-dot" aria-hidden="true">
              ·
            </span>
            <span>{pass.route_kind === "local" ? "One-way local bus pass" : "One-way coach pass"}</span>
          </div>
        </div>

        <div className="pass-perf" aria-hidden="true">
          <span className="pass-perf__line" />
        </div>

        <div className="pass-ticket__stub">
          <div className="pass-legs">
            <div className="pass-leg">
              <span className="pass-leg__label">
                <span className="pass-leg__pin pass-leg__pin--on" aria-hidden="true" />
                Get on at
              </span>
              <span className="pass-leg__name">{pass.boarding_stop_name}</span>
            </div>
            <span className="pass-legs__arrow" aria-hidden="true">
              <ArrowRight size={16} />
            </span>
            <div className="pass-leg pass-leg--to">
              <span className="pass-leg__label">
                <MapPin size={11} aria-hidden="true" />
                Get off at
              </span>
              <span className="pass-leg__name">{pass.alighting_stop_name}</span>
            </div>
          </div>

          <div className="pass-meta">
            <div className="pass-meta__item">
              <span className="pass-meta__label">Passengers</span>
              <span className="pass-meta__value">{plural(pass.passengers, "passenger")}</span>
              <span className="pass-meta__sub">{passengerBreakdown(pass.passengers)}</span>
            </div>
            {trip?.bus_label && (
              <div className="pass-meta__item">
                <span className="pass-meta__label">Bus</span>
                <span className="pass-meta__value">{trip.bus_label}</span>
                <span className="pass-meta__sub">{trip.registration}</span>
              </div>
            )}
            <div className="pass-meta__item">
              <span className="pass-meta__label">Valid until</span>
              <span className="pass-meta__value">{formatTime(pass.valid_until)}</span>
              <span className="pass-meta__sub">{formatDateShort(pass.valid_until)}</span>
            </div>
            <div className="pass-meta__item">
              <span className="pass-meta__label">{pass.status === "cancelled" ? "Refunded" : "Paid"}</span>
              <span className="pass-meta__value">{formatCredits(pass.total_credits)}</span>
              <span className="pass-meta__sub">
                {formatCredits(pass.unit_fare_credits)} × {pass.passengers}
              </span>
            </div>
            <div className="pass-meta__item">
              <span className="pass-meta__label">Booked</span>
              <span className="pass-meta__value">{formatTime(pass.created_at)}</span>
              <span className="pass-meta__sub">{formatDateShort(pass.created_at)}</span>
            </div>
          </div>
        </div>
      </section>

      {/* ---------- Status helper ---------- */}
      <section className={`pass-help pass-help--${helper.tone}`} aria-label="What to do next">
        <div className="pass-help__icon" aria-hidden="true">
          {helper.icon}
        </div>
        <div className="grow">
          <h2 className="pass-help__title">{helper.title}</h2>
          <p className="pass-help__text">{helper.text}</p>
          {isActive && pass.valid_until && (
            <p className="pass-help__valid">
              <Clock size={13} aria-hidden="true" /> Valid until {formatTime(pass.valid_until)}
            </p>
          )}
          {rebookable && (
            <div className="pass-help__actions">
              <Link to={`/book/${pass.route_id}`} className="section-link">
                Buy another pass <ChevronRight size={14} aria-hidden="true" />
              </Link>
              <Link to="/wallet" className="section-link">
                View wallet <ChevronRight size={14} aria-hidden="true" />
              </Link>
            </div>
          )}
        </div>
      </section>

      {/* ---------- Live bus strip ---------- */}
      {showLive && trip && (
        <section className="pass-live" aria-label="Live bus information">
          <div className="pass-live__head">
            <span className="pass-live__label">
              {trip.status === "running" ? <LiveDot /> : <TriangleAlert size={14} aria-hidden="true" />}
              {trip.status === "running" ? "Live bus" : "Bus paused"}
            </span>
            <span className="pass-live__demo">Demo: simulated bus, not GPS</span>
          </div>

          {trip.status === "suspended" ? (
            <p className="pass-live__paused">
              <strong>{trip.bus_label}</strong> is paused right now. Check service alerts or ask the driver for the
              latest before you travel.
            </p>
          ) : (
            <>
              <div className="pass-live__main">
                <span className="pass-live__bus">
                  <Bus size={17} aria-hidden="true" /> {trip.bus_label}
                </span>
                <CrowdingPill crowding={trip.crowding} occupancyPercent={trip.occupancy_percent} />
              </div>
              <div className="pass-live__next">
                {trip.next_stop ? (
                  <>
                    <span className="pass-live__next-text">
                      Next stop: <strong>{trip.next_stop.name}</strong>
                    </span>
                    <span className="pass-live__eta">
                      <Clock size={12} aria-hidden="true" /> {formatEta(trip.next_stop.eta_minutes)}
                    </span>
                  </>
                ) : (
                  <span className="pass-live__next-text">This bus is arriving at its last stop.</span>
                )}
              </div>
            </>
          )}

          <div className="pass-live__links">
            <Link to={`/routes/${pass.route_id}`} className="pass-live__link">
              View route &amp; live details <ChevronRight size={14} aria-hidden="true" />
            </Link>
            <Link to={`/alerts`} className="pass-live__link pass-live__link--muted">
              Service alerts
            </Link>
          </div>
        </section>
      )}

      {showLive && !trip && (
        <div className="pass-ended" role="status">
          <Info size={15} aria-hidden="true" />
          <span>Live bus info isn't available for this pass right now — the bus may have finished its run. Ask the driver if you're unsure.</span>
        </div>
      )}

      {/* ---------- Report a concern (opens the shared ReportSheet) ---------- */}
      <section className="pass-report" aria-label="Report a concern about this trip">
        <button type="button" className="pass-report__btn" onClick={openReport} aria-haspopup="dialog">
          <span className="pass-report__icon" aria-hidden="true">
            <Flag size={16} />
          </span>
          <span className="grow pass-report__text">
            <span className="pass-report__title">Report a concern</span>
            <span className="pass-report__desc">
              Something not right on this trip? Reports go to {pass.operator_name} and the TransitHub team — your name
              and number are never shared.
            </span>
          </span>
          <ChevronRight size={17} aria-hidden="true" className="pass-report__chev" />
        </button>
      </section>

      {/* ---------- Footer actions ---------- */}
      <footer className="pass-foot">
        <div className="pass-foot__actions">
          {isActive && (
            <Button
              variant="danger-soft"
              size="lg"
              full
              icon={<Undo2 size={17} aria-hidden="true" />}
              onClick={openCancel}
              className="pass-cancel-btn"
            >
              Cancel pass &amp; refund
            </Button>
          )}
          <Link to="/" className={`btn btn--lg btn--full ${isActive ? "btn--secondary" : "btn--primary"}`}>
            <House size={17} aria-hidden="true" /> Back to home
          </Link>
          <Link to="/wallet" className="pass-foot__wallet-link">
            View wallet &amp; pass history
          </Link>
        </div>
        <p className="pass-foot__demo">
          <QrCode size={13} aria-hidden="true" />
          <span>
            Demo boarding pass — buses are simulated and credits aren't real money. This is a boarding pass for your
            chosen bus, not a reserved seat; if it's full you may stand when the operator allows it.
          </span>
        </p>
      </footer>

      {/* ---------- Cancel confirmation sheet ---------- */}
      <Sheet
        open={sheetOpen && isActive}
        onClose={closeSheet}
        title="Cancel this pass?"
        footer={
          <>
            <Button variant="secondary" className="pass-sheet-btn" onClick={closeSheet} disabled={cancelling}>
              Keep pass
            </Button>
            <Button
              variant="danger"
              className="pass-sheet-btn"
              onClick={() => void confirmCancel()}
              loading={cancelling}
              icon={!cancelling ? <Undo2 size={16} aria-hidden="true" /> : undefined}
            >
              {cancelling ? "Cancelling…" : "Cancel & refund"}
            </Button>
          </>
        }
      >
        <div className="pass-cancel">
          <div className="pass-cancel__icon" aria-hidden="true">
            <Undo2 size={22} />
          </div>
          <p className="pass-cancel__lead">
            You'll get <strong>{formatCredits(pass.total_credits)}</strong> back to your wallet. This can't be undone.
          </p>
          <div className="pass-cancel__summary">
            <div>
              <span>Pass</span>
              <strong className="mono">{pass.reference}</strong>
            </div>
            <div>
              <span>Route</span>
              <strong>
                {pass.route_code} · {pass.route_name}
              </strong>
            </div>
            <div>
              <span>Passengers</span>
              <strong>
                {plural(pass.passengers, "passenger")} · {passengerBreakdown(pass.passengers)}
              </strong>
            </div>
            <div>
              <span>Refund to wallet</span>
              <strong className="pass-cancel__refund">+{formatCredits(pass.total_credits)}</strong>
            </div>
          </div>
          <p className="help pass-cancel__help">
            Only passes that haven't been boarded can be cancelled. Once the driver has boarded your code, the pass
            can't be refunded.
          </p>
          {cancelError && (
            <p className="error-text pass-cancel__error" role="alert">
              <CircleAlert size={15} aria-hidden="true" />
              <span>{cancelError}</span>
            </p>
          )}
        </div>
      </Sheet>

      {/* ---------- Report a concern sheet ---------- */}
      <ReportSheet
        open={reportOpen}
        onClose={closeReport}
        tripId={pass.trip_id}
        contextLabel={reportContext(pass, trip)}
        onReported={handleReported}
      />

      <Toast message={toast} />
    </div>
  );
}
