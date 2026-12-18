import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent as ReactKeyboardEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  ArrowLeft,
  Bus,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  Clock,
  Compass,
  Info,
  LockKeyhole,
  MapPin,
  Minus,
  Plus,
  ShieldCheck,
  Ticket,
  TicketX,
  Users,
  Wallet as WalletIcon,
} from "lucide-react";
import { api, ApiError } from "../../lib/api";
import type { LiveTrip, Quote, RouteDetail, RouteStop } from "../../lib/types";
import { useDocumentTitle, usePolling } from "../../lib/hooks";
import { useWallet } from "../../lib/wallet";
import { formatCredits, formatEta, formatRand, passengerBreakdown, routeKindLabel } from "../../lib/format";
import {
  BackButton,
  Button,
  Card,
  CrowdingPill,
  EmptyState,
  ErrorState,
  RouteBadge,
  Skeleton,
} from "../../components/ui";
import "./BookPage.css";

const MAX_PASSENGERS = 6;
const TOPUPS = [20, 50, 100] as const;

/* ------------------------------------------------------------------ */
/* Live ETA helpers                                                    */
/* ------------------------------------------------------------------ */

type LatLng = [number, number];

function haversineKm(a: LatLng, b: LatLng): number {
  const R = 6371;
  const dLat = ((b[0] - a[0]) * Math.PI) / 180;
  const dLng = ((b[1] - a[1]) * Math.PI) / 180;
  const la1 = (a[0] * Math.PI) / 180;
  const la2 = (b[0] * Math.PI) / 180;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(la1) * Math.cos(la2) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}

/**
 * Where each stop sits along the route path as a fraction 0..1.
 * The API guarantees stops are vertices of the route path, so the nearest
 * path vertex gives the stop's position along the loop.
 */
function computeStopFracs(path: LatLng[], stops: RouteStop[]): Record<string, number> {
  const fracs: Record<string, number> = {};
  if (path.length < 2 || stops.length === 0) return fracs;
  const cum: number[] = [0];
  for (let i = 1; i < path.length; i++) cum.push(cum[i - 1] + haversineKm(path[i - 1], path[i]));
  const total = cum[cum.length - 1] || 1;
  for (const stop of stops) {
    let best = 0;
    let bestD = Infinity;
    for (let i = 0; i < path.length; i++) {
      const d = haversineKm(path[i], [stop.lat, stop.lng]);
      if (d < bestD) {
        bestD = d;
        best = i;
      }
    }
    fracs[stop.stop_id] = cum[best] / total;
  }
  return fracs;
}

/**
 * Demo sim laps take 360–480 s. We only need the other bus's ETA for the
 * "switch bus" chips; the next bus always uses the authoritative stop ETA
 * from the route payload.
 */
function inferSimSeconds(trip: LiveTrip, fracs: Record<string, number>): number {
  const next = trip.next_stop;
  if (next) {
    const f = fracs[next.stop_id];
    if (f !== undefined) {
      const wait = f - trip.progress;
      if (wait > 0.02 && next.eta_minutes >= 3) {
        return Math.min(600, Math.max(300, (next.eta_minutes * 60) / wait));
      }
    }
  }
  return 420;
}

interface BusOption {
  trip: LiveTrip;
  etaMinutes: number;
  isNext: boolean;
}

/** Running trips ordered by how soon they reach the chosen boarding stop. */
function busOptionsAtStop(route: RouteDetail, boardStopId: string): BusOption[] {
  const running = route.live_trips.filter((t) => t.status === "running");
  if (running.length === 0) return [];
  const fracs = computeStopFracs(route.path, route.stops);
  const target = fracs[boardStopId];
  const boardStop = route.stops.find((s) => s.stop_id === boardStopId);
  if (target === undefined) {
    return running.map((trip) => ({ trip, etaMinutes: trip.next_stop?.eta_minutes ?? 1, isNext: false }));
  }
  const waits = running
    .map((trip) => ({ trip, wait: (target - trip.progress + 1) % 1 }))
    .sort((a, b) => a.wait - b.wait);
  return waits.map(({ trip, wait }, i) => {
    if (i === 0) {
      return {
        trip,
        etaMinutes: boardStop?.eta_minutes ?? Math.max(1, Math.round((wait * inferSimSeconds(trip, fracs)) / 60)),
        isNext: true,
      };
    }
    return { trip, etaMinutes: Math.max(1, Math.round((wait * inferSimSeconds(trip, fracs)) / 60)), isNext: false };
  });
}

function makeIdemKey(): string {
  try {
    return crypto.randomUUID();
  } catch {
    return `idem-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  }
}

function payErrorTitle(code: string): string {
  switch (code) {
    case "INSUFFICIENT_CREDITS":
      return "Not enough credits";
    case "INVALID_PIN":
      return "That PIN didn't work";
    case "PIN_NOT_SET":
      return "Set your PIN first";
    case "TRIP_NOT_BOOKABLE":
      return "This bus isn't taking passes";
    case "TRIP_NOT_FOUND":
      return "This bus is no longer available";
    case "ROUTE_NOT_BOOKABLE":
      return "Bookings aren't open for this route";
    case "OPERATOR_UNAVAILABLE":
      return "This operator is temporarily unavailable";
    case "ROUTE_NOT_FOUND":
      return "This route isn't available right now";
    case "NETWORK":
      return "Couldn't reach TransitHub";
    case "STOP_ORDER":
      return "Check your stops";
    default:
      return "We couldn't complete your payment";
  }
}

/* ------------------------------------------------------------------ */
/* Small building blocks                                               */
/* ------------------------------------------------------------------ */

function RouteSummary({ route }: { route: RouteDetail }) {
  return (
    <Card pad="sm" className="book-route">
      <span className="book-route__stripe" style={{ background: route.color }} aria-hidden="true" />
      <RouteBadge code={route.code} color={route.color} />
      <div className="grow">
        <div className="book-route__name">{route.name}</div>
        <div className="book-route__meta">
          {route.operator_name} · {routeKindLabel(route.kind)}
        </div>
      </div>
      <div className="book-route__fare">
        <span>{formatCredits(route.fare_credits)}</span>
        <small>per person</small>
      </div>
    </Card>
  );
}

function StepHead({ id, n, title, hint, pay = false }: { id: string; n: number; title: string; hint?: string; pay?: boolean }) {
  return (
    <div className="book-step__head">
      <span className={`book-step__num ${pay ? "book-step__num--pay" : ""}`} aria-hidden="true">
        {n}
      </span>
      <div className="grow">
        <h2 className="book-step__title" id={id}>
          {title}
        </h2>
        {hint && <p className="book-step__hint">{hint}</p>}
      </div>
    </div>
  );
}

function BookSkeleton() {
  return (
    <div aria-busy="true">
      <div className="book-head">
        <Skeleton width={42} height={42} radius={999} />
        <div className="grow">
          <Skeleton width={90} height={11} />
          <div style={{ height: 8 }} />
          <Skeleton width={150} height={26} radius={8} />
        </div>
        <Skeleton width={86} height={36} radius={999} />
      </div>
      <div className="book-skel-card book-skel-card--row">
        <Skeleton width={50} height={28} radius={9} />
        <div className="grow">
          <Skeleton width="62%" height={16} />
          <div style={{ height: 7 }} />
          <Skeleton width="42%" height={12} />
        </div>
      </div>
      {[0, 1, 2].map((i) => (
        <div className="book-skel-card" key={i}>
          <div className="row">
            <Skeleton width={26} height={26} radius={999} />
            <Skeleton width="52%" height={17} />
          </div>
          <div style={{ height: 14 }} />
          <Skeleton height={52} radius={14} />
          <div style={{ height: 8 }} />
          <Skeleton height={52} radius={14} />
          {i !== 1 && (
            <>
              <div style={{ height: 8 }} />
              <Skeleton height={52} radius={14} />
            </>
          )}
        </div>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

export default function BookPage() {
  const { routeId = "" } = useParams<{ routeId: string }>();
  const [search] = useSearchParams();
  const boardParam = search.get("board") ?? "";
  const tripParam = search.get("trip") ?? "";
  // Remount the flow when the route changes so selections, PIN and errors reset.
  return <BookView key={routeId} routeId={routeId} boardParam={boardParam} tripParam={tripParam} />;
}

function BookView({ routeId, boardParam, tripParam }: { routeId: string; boardParam: string; tripParam: string }) {
  const navigate = useNavigate();
  useDocumentTitle("Buy a pass");

  const { wallet, loading: walletLoading, error: walletError, refresh: refreshWallet, setWallet } = useWallet();
  const poll = usePolling(() => api.getRoute(routeId), 4000, Boolean(routeId));
  const route = poll.data;

  /* ---- selections ---- */
  const [boardId, setBoardId] = useState("");
  const [alightId, setAlightId] = useState("");
  const [passengers, setPassengers] = useState(1);
  const [tripChoice, setTripChoice] = useState<string | null>(null);
  const initRef = useRef(false);

  /* ---- quote ---- */
  const [quote, setQuote] = useState<{ key: string; data: Quote } | null>(null);
  const [quoteError, setQuoteError] = useState<string | null>(null);

  /* ---- payment ---- */
  const [pin, setPin] = useState("");
  const [confirmPin, setConfirmPin] = useState("");
  const [localPinSet, setLocalPinSet] = useState(false);
  const [forcePinSetup, setForcePinSetup] = useState(false);
  const [pinError, setPinError] = useState<string | null>(null);
  const [paying, setPaying] = useState(false);
  const payingRef = useRef(false);
  const [payError, setPayError] = useState<{ code: string; message: string } | null>(null);
  const [topUpLoading, setTopUpLoading] = useState<number | null>(null);
  const [topupError, setTopupError] = useState<string | null>(null);
  const [addedMsg, setAddedMsg] = useState<string | null>(null);
  const idemRef = useRef<{ sig: string; key: string }>({ sig: "", key: "" });
  const pinRef = useRef<HTMLInputElement>(null);
  const confirmRef = useRef<HTMLInputElement>(null);
  const payRef = useRef<HTMLDivElement>(null);

  /* Pull a fresh wallet on mount so the balance and PIN state are current. */
  useEffect(() => {
    void refreshWallet();
  }, [refreshWallet]);

  /* First-load defaults: origin (or ?board=) → destination; ?trip= if running. */
  useEffect(() => {
    if (!route || initRef.current) return;
    initRef.current = true;
    const stops = route.stops;
    const last = stops[stops.length - 1];
    const found = stops.find((s) => s.stop_id === boardParam && s.order < stops.length - 1);
    setBoardId((found ?? stops[0])?.stop_id ?? "");
    setAlightId(last?.stop_id ?? "");
    if (tripParam && route.live_trips.some((t) => t.trip_id === tripParam && t.status === "running")) {
      setTripChoice(tripParam);
    }
  }, [route, boardParam, tripParam]);

  /* ---- derived selections ---- */
  const stops = route?.stops ?? [];
  const lastStop = stops[stops.length - 1];
  const boardStops = lastStop ? stops.filter((s) => s.order < lastStop.order) : [];
  const boardStop = stops.find((s) => s.stop_id === boardId) ?? null;
  const alightOptions = boardStop ? stops.filter((s) => s.order > boardStop.order) : [];
  const alightStop = stops.find((s) => s.stop_id === alightId) ?? null;
  const pairValid = Boolean(boardStop && alightStop && alightStop.order > boardStop.order);

  const options = route && boardStop ? busOptionsAtStop(route, boardStop.stop_id) : [];
  const paused = route ? route.live_trips.filter((t) => t.status === "suspended") : [];
  const effectiveTripId = options.some((o) => o.trip.trip_id === tripChoice)
    ? tripChoice
    : (options[0]?.trip.trip_id ?? null);
  const selectedOption = options.find((o) => o.trip.trip_id === effectiveTripId) ?? null;
  const trip = selectedOption?.trip ?? null;

  /* Drop a manual bus choice once that bus is no longer running. */
  useEffect(() => {
    if (tripChoice && route && !options.some((o) => o.trip.trip_id === tripChoice)) setTripChoice(null);
  }, [route, options, tripChoice]);

  /* ---- authoritative quote (debounced; never for long-distance) ---- */
  const quoteKey = route?.booking_enabled && pairValid && trip ? `${trip.trip_id}|${boardId}|${alightId}|${passengers}` : "";
  useEffect(() => {
    if (!quoteKey) {
      setQuote(null);
      setQuoteError(null);
      return;
    }
    let cancelled = false;
    setQuoteError(null);
    const timer = window.setTimeout(async () => {
      try {
        const data = await api.quote({
          trip_id: trip?.trip_id ?? "",
          boarding_stop_id: boardId,
          alighting_stop_id: alightId,
          passengers,
        });
        if (!cancelled) {
          setQuote({ key: quoteKey, data });
          setQuoteError(null);
        }
      } catch (e) {
        if (!cancelled) {
          setQuote(null);
          setQuoteError(e instanceof ApiError ? e.message : "We couldn't confirm this fare right now.");
        }
      }
    }, 180);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
    // quoteKey changes whenever any quoted input changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [quoteKey]);

  const activeQuote = quote && quote.key === quoteKey ? quote.data : null;
  const unitFare = activeQuote?.unit_fare_credits ?? route?.fare_credits ?? 0;
  const total = activeQuote?.total_credits ?? unitFare * passengers;
  const balance = wallet ? wallet.credits : (activeQuote?.balance_credits ?? null);
  const sufficient = balance === null || balance >= total;
  const insufficient = Boolean(wallet) && (!sufficient || payError?.code === "INSUFFICIENT_CREDITS");

  const pinIsSet = Boolean(wallet?.pin_set) || localPinSet;
  const needPinSetup = forcePinSetup || !pinIsSet;

  /* ---- handlers ---- */
  function clearPayError() {
    if (payError) setPayError(null);
  }

  function handleBoard(id: string) {
    setBoardId(id);
    const newBoard = stops.find((s) => s.stop_id === id);
    const current = stops.find((s) => s.stop_id === alightId);
    if (!newBoard || !current || current.order <= newBoard.order) {
      setAlightId(lastStop?.stop_id ?? "");
    }
    clearPayError();
  }

  function handleAlight(id: string) {
    setAlightId(id);
    clearPayError();
  }

  function changePassengers(delta: number) {
    setPassengers((n) => Math.min(MAX_PASSENGERS, Math.max(1, n + delta)));
    clearPayError();
  }

  function selectTrip(id: string) {
    setTripChoice(id);
    clearPayError();
  }

  function handlePinChange(raw: string, which: "pin" | "confirm") {
    const digits = raw.replace(/\D/g, "").slice(0, 4);
    if (which === "pin") setPin(digits);
    else setConfirmPin(digits);
    if (pinError) setPinError(null);
    if (payError?.code === "INVALID_PIN" || payError?.code === "PIN_NOT_SET") clearPayError();
  }

  function focusPin(which: "pin" | "confirm" = "pin") {
    window.setTimeout(() => {
      (which === "confirm" ? confirmRef : pinRef).current?.focus();
      payRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 40);
  }

  function onPinKeyDown(e: ReactKeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter") {
      e.preventDefault();
      void handlePay();
    }
  }

  async function handleTopUp(amount: number) {
    if (topUpLoading !== null) return;
    setTopUpLoading(amount);
    setTopupError(null);
    setPayError(null);
    try {
      const res = await api.topup(amount);
      setWallet(res.wallet);
      setAddedMsg(`Added ${amount} demo credits. You now have ${formatCredits(res.wallet.credits)}.`);
    } catch (e) {
      const err = e instanceof ApiError ? e : null;
      setTopupError(
        err?.code === "NETWORK"
          ? "We couldn't reach TransitHub to add credits. Check your connection and try again."
          : (err?.message ?? "We couldn't add credits right now. Please try again.")
      );
    } finally {
      setTopUpLoading(null);
    }
  }

  async function handlePay() {
    if (payingRef.current) return;
    setAddedMsg(null);

    if (!route || !trip || !boardStop || !alightStop || !pairValid) {
      setPayError({
        code: "VALIDATION",
        message: trip
          ? "Choose where you're getting on and off before paying."
          : "No bus is running right now, so there's nothing to pay for. Check back in a few minutes.",
      });
      payRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    if (!wallet) {
      setPayError({ code: "NO_WALLET", message: "Your wallet hasn't loaded yet. Check your connection and try again." });
      return;
    }
    if (insufficient) {
      setPayError({
        code: "INSUFFICIENT_CREDITS",
        message: `This pass costs ${formatCredits(total)} and your wallet has ${formatCredits(wallet.credits)}. Add demo credits below, then try again.`,
      });
      payRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }

    if (needPinSetup) {
      if (!/^\d{4}$/.test(pin)) {
        setPinError("Choose a 4-digit PIN (numbers only).");
        focusPin("pin");
        return;
      }
      if (pin !== confirmPin) {
        setPinError("Those PINs don't match. Try again.");
        focusPin("confirm");
        return;
      }
    } else if (!/^\d{4}$/.test(pin)) {
      setPinError("Enter your 4-digit PIN to pay.");
      focusPin("pin");
      return;
    }

    const sig = `${trip.trip_id}|${boardId}|${alightId}|${passengers}`;
    if (idemRef.current.sig !== sig || !idemRef.current.key) {
      idemRef.current = { sig, key: makeIdemKey() };
    }
    const idempotencyKey = idemRef.current.key;

    payingRef.current = true;
    setPaying(true);
    setPinError(null);
    setPayError(null);

    try {
      if (needPinSetup) {
        await api.setPin(pin);
        setLocalPinSet(true);
        setForcePinSetup(false);
        setPinError(null);
        await refreshWallet();
      }
      const res = await api.createPass(
        { trip_id: trip.trip_id, boarding_stop_id: boardId, alighting_stop_id: alightId, passengers, pin },
        idempotencyKey
      );
      idemRef.current = { sig: "", key: "" };
      setWallet(res.wallet);
      navigate(`/pass/${res.pass.id}`, { replace: true });
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError("We couldn't complete your payment. Please try again.", "UNKNOWN", 0);
      if (err.code === "INVALID_PIN") {
        setPin("");
        setPinError("That PIN doesn't match. Try again.");
        focusPin("pin");
      } else if (err.code === "PIN_NOT_SET") {
        setPin("");
        setConfirmPin("");
        const fresh = await refreshWallet();
        if (fresh?.pin_set) {
          setLocalPinSet(true);
          setForcePinSetup(false);
          setPinError("Your PIN is already set on this device. Enter it to pay.");
        } else {
          setLocalPinSet(false);
          setForcePinSetup(true);
          setPinError("Set your 4-digit PIN to continue.");
        }
        focusPin("pin");
      } else if (err.code === "PIN_REQUIRED") {
        setPin("");
        setConfirmPin("");
        setLocalPinSet(true);
        setForcePinSetup(false);
        await refreshWallet();
        setPinError("Your PIN is already set on this device. Enter your PIN to pay instead.");
        focusPin("pin");
      } else if (err.code === "INSUFFICIENT_CREDITS") {
        setPayError({ code: err.code, message: err.message });
        void refreshWallet();
        payRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      } else if (err.code === "NETWORK" || err.status === 0) {
        setPayError({
          code: "NETWORK",
          message:
            "We couldn't reach TransitHub to confirm your payment. Check your connection and try again — you won't be charged twice.",
        });
        // The charge may have reached the server before the response was lost.
        void refreshWallet();
      } else {
        setPayError({ code: err.code, message: err.message || "We couldn't complete your payment. Please try again." });
        if (
          [
            "TRIP_NOT_BOOKABLE",
            "TRIP_NOT_FOUND",
            "ROUTE_NOT_BOOKABLE",
            "ROUTE_NOT_FOUND",
            "OPERATOR_UNAVAILABLE",
            "STOP_ORDER",
            "STOP_NOT_FOUND",
          ].includes(err.code)
        ) {
          void poll.refresh();
        }
      }
    } finally {
      payingRef.current = false;
      setPaying(false);
    }
  }

  /* ---- page-level states ---- */
  if (!route) {
    const failed = Boolean(poll.error) && !poll.loading;
    if (!failed) {
      return (
        <div className="page page--focused book-page">
          <BookSkeleton />
        </div>
      );
    }
    const notFound = poll.error instanceof ApiError && (poll.error.status === 404 || poll.error.code === "ROUTE_NOT_FOUND");
    return (
      <div className="page page--focused book-page">
        <header className="book-head">
          <BackButton to="/routes" label="Back to routes" />
          <div className="grow">
            <div className="eyebrow">Checkout</div>
            <h1 className="book-title">Buy a pass</h1>
          </div>
        </header>
        <Card className="book-state">
          {notFound ? (
            <EmptyState
              icon={<Compass size={24} aria-hidden="true" />}
              title="We couldn't find that route"
              description="It may have been removed, or the link is wrong. Let's get you back to the routes list."
              action={
                <Link to="/routes" className="btn btn--primary">
                  Browse routes
                </Link>
              }
            />
          ) : (
            <ErrorState
              title="We couldn't load this route"
              message={poll.error?.message || "Check your connection and try again."}
              onRetry={() => void poll.refresh()}
            />
          )}
        </Card>
      </div>
    );
  }

  /* Long-distance coach routes: never show a checkout or call quote. */
  if (!route.booking_enabled) {
    return (
      <div className="page page--focused book-page">
        <header className="book-head">
          <BackButton to={`/routes/${route.id}`} label="Back to route" />
          <div className="grow">
            <div className="eyebrow">Checkout</div>
            <h1 className="book-title">Buy a pass</h1>
          </div>
        </header>
        <RouteSummary route={route} />
        <Card className="book-blocked">
          <div className="book-blocked__icon" aria-hidden="true">
            <TicketX size={26} />
          </div>
          <h2 className="book-blocked__title">Seat bookings aren't open yet</h2>
          <p className="book-blocked__lead">
            {route.booking_note || "Seat reservations for this route aren't available in the app yet."}
          </p>
          <p className="book-blocked__text">
            TransitHub can only sell boarding passes for local bus routes right now. Long-distance coach seats are
            booked at the counter for now — in-app seat reservations are planned for Phase 2.
          </p>
          <div className="book-blocked__actions">
            <Link to={`/routes/${route.id}`} className="btn btn--primary btn--full">
              <ArrowLeft size={16} aria-hidden="true" /> Back to route
            </Link>
            <Link to="/routes?kind=local" className="btn btn--secondary btn--full">
              Find a local bus
            </Link>
          </div>
        </Card>
      </div>
    );
  }

  /* A route with fewer than two stops can't be booked; should never happen with seed data. */
  if (stops.length < 2) {
    return (
      <div className="page page--focused book-page">
        <header className="book-head">
          <BackButton to={`/routes/${route.id}`} label="Back to route" />
          <div className="grow">
            <div className="eyebrow">Checkout</div>
            <h1 className="book-title">Buy a pass</h1>
          </div>
        </header>
        <RouteSummary route={route} />
        <Card className="book-state">
          <EmptyState
            icon={<Bus size={24} aria-hidden="true" />}
            title="This route isn't ready for booking"
            description="We don't have stop details for this route yet. Head back to the route page to see the latest."
            action={
              <Link to={`/routes/${route.id}`} className="btn btn--primary">
                Back to route
              </Link>
            }
          />
        </Card>
      </div>
    );
  }

  const canPay = Boolean(trip && pairValid && wallet && !insufficient && !paying);
  const payLabel = paying
    ? "Paying…"
    : !trip
      ? "No bus running"
      : insufficient
        ? "Not enough credits"
        : needPinSetup
          ? `Set PIN & pay ${formatCredits(total)}`
          : `Pay ${formatCredits(total)}`;

  return (
    <div className="page page--focused book-page">
      <header className="book-head">
        <BackButton to={`/routes/${route.id}`} label="Back to route" />
        <div className="grow">
          <div className="eyebrow">Checkout</div>
          <h1 className="book-title">Buy a pass</h1>
        </div>
        {wallet ? (
          <Link to="/wallet" className="book-balance" aria-label={`Wallet balance ${formatCredits(wallet.credits)}. Open wallet`}>
            <span className="book-balance__coin" aria-hidden="true">
              <WalletIcon size={14} />
            </span>
            <span>{wallet.credits}</span>
            <span className="book-balance__unit">cr</span>
          </Link>
        ) : walletLoading ? (
          <Skeleton width={78} height={34} radius={999} />
        ) : (
          <Link to="/wallet" className="book-balance" aria-label="Open wallet">
            <span className="book-balance__coin" aria-hidden="true">
              <WalletIcon size={14} />
            </span>
            <span className="book-balance__unit">Wallet</span>
          </Link>
        )}
      </header>

      <RouteSummary route={route} />

      <div className="book-steps">
        {/* 1 — where are you getting on? */}
        <section className="card book-step" aria-labelledby="book-h-board">
          <StepHead
            id="book-h-board"
            n={1}
            title="Where are you getting on?"
            hint="Pick the stop where you'll wait for the bus."
          />
          <div className="book-stops" role="radiogroup" aria-labelledby="book-h-board">
            {boardStops.map((s) => {
              const checked = boardId === s.stop_id;
              const etaLabel = s.eta_minutes !== null ? formatEta(s.eta_minutes) : "No live bus";
              return (
                <label key={s.stop_id} className={`book-stop ${checked ? "is-selected" : ""}`}>
                  <input
                    type="radio"
                    name="book-board"
                    className="book-stop__input"
                    value={s.stop_id}
                    checked={checked}
                    onChange={() => handleBoard(s.stop_id)}
                    aria-label={`${s.name}, ${s.area}. Next bus: ${etaLabel}`}
                  />
                  <span className="book-stop__radio" aria-hidden="true" />
                  <span className="book-stop__body">
                    <span className="book-stop__name">{s.name}</span>
                    <span className="book-stop__area">{s.area}</span>
                  </span>
                  {s.eta_minutes !== null ? (
                    <span className="book-stop__eta">
                      <Clock size={12} aria-hidden="true" /> {formatEta(s.eta_minutes)}
                    </span>
                  ) : (
                    <span className="book-stop__eta book-stop__eta--off">No bus live</span>
                  )}
                </label>
              );
            })}
          </div>
          {lastStop && (
            <p className="book-stops__foot">
              <MapPin size={12} aria-hidden="true" /> This route ends at {lastStop.name}
            </p>
          )}
        </section>

        {/* 2 — where are you getting off? */}
        <section className="card book-step" aria-labelledby="book-h-alight">
          <StepHead
            id="book-h-alight"
            n={2}
            title="Where are you getting off?"
            hint="We'll show the driver where to let you off."
          />
          {alightOptions.length === 0 ? (
            <p className="notice notice--amber" role="status">
              <Info size={15} aria-hidden="true" />
              <span>Pick a boarding stop earlier on the route so there's a stop to get off at.</span>
            </p>
          ) : (
            <div className="book-stops" role="radiogroup" aria-labelledby="book-h-alight">
              {alightOptions.map((s) => {
                const checked = alightId === s.stop_id;
                const rideMins = boardStop ? Math.max(0, s.minutes_from_origin - boardStop.minutes_from_origin) : 0;
                return (
                  <label key={s.stop_id} className={`book-stop book-stop--alight ${checked ? "is-selected" : ""}`}>
                    <input
                      type="radio"
                      name="book-alight"
                      className="book-stop__input"
                      value={s.stop_id}
                      checked={checked}
                      onChange={() => handleAlight(s.stop_id)}
                      aria-label={`${s.name}, ${s.area}${rideMins > 0 ? `. About ${rideMins} minutes ride` : ""}`}
                    />
                    <span className="book-stop__radio" aria-hidden="true" />
                    <span className="book-stop__body">
                      <span className="book-stop__name">{s.name}</span>
                      <span className="book-stop__area">{s.area}</span>
                    </span>
                    {rideMins > 0 && (
                      <span className="book-stop__eta book-stop__eta--ride">
                        <Clock size={12} aria-hidden="true" /> ≈ {rideMins} min
                      </span>
                    )}
                  </label>
                );
              })}
            </div>
          )}
        </section>

        {/* 3 — who's riding? */}
        <section className="card book-step" aria-labelledby="book-h-pax">
          <StepHead
            id="book-h-pax"
            n={3}
            title="Who's riding?"
            hint="Just you, or paying for someone without a phone too?"
          />
          <div className="book-pax">
            <div className="book-pax__info">
              <span className="book-pax__break">{passengerBreakdown(passengers)}</span>
              <span className="book-pax__sub">
                {passengers === 1 ? "1 passenger" : `${passengers} passengers`} · {formatCredits(unitFare)} each
              </span>
            </div>
            <div className="book-stepper" role="group" aria-label="Number of passengers">
              <button
                type="button"
                className="book-stepper__btn"
                onClick={() => changePassengers(-1)}
                disabled={passengers <= 1}
                aria-label="Remove one passenger"
              >
                <Minus size={19} aria-hidden="true" />
              </button>
              <span className="book-stepper__count" aria-live="polite" aria-atomic="true">
                <strong>{passengers}</strong>
                <small>{passengers === 1 ? "passenger" : "passengers"}</small>
              </span>
              <button
                type="button"
                className="book-stepper__btn"
                onClick={() => changePassengers(1)}
                disabled={passengers >= MAX_PASSENGERS}
                aria-label="Add one passenger"
              >
                <Plus size={19} aria-hidden="true" />
              </button>
            </div>
          </div>
          <p className="book-pax__help">
            <Users size={15} aria-hidden="true" />
            <span>
              Paying for someone without a phone? Add them here — the driver will see{" "}
              <strong>
                {passengers} {passengers === 1 ? "passenger" : "passengers"}
              </strong>{" "}
              getting on and where they're getting off.
            </span>
          </p>
          {passengers >= MAX_PASSENGERS && (
            <p className="help book-pax__limit">A group can be up to 6 people. For a bigger group, buy a second pass.</p>
          )}
        </section>

        {/* 4 — your bus */}
        <section className="card book-step" aria-labelledby="book-h-bus">
          <StepHead
            id="book-h-bus"
            n={4}
            title="Your bus"
            hint="Your pass goes to the driver of the bus you choose."
          />
          {options.length === 0 ? (
            <div className="book-empty" role="status">
              <div className="book-empty__icon" aria-hidden="true">
                <Bus size={20} />
              </div>
              <div>
                <div className="book-empty__title">No bus running right now</div>
                <p className="book-empty__text">
                  There's no live bus on this route at the moment, so passes can't be bought right now. Check the
                  schedule, or try again in a few minutes.
                </p>
                <Link to={`/routes/${route.id}`} className="section-link book-empty__link">
                  View route &amp; schedule <ChevronRight size={14} aria-hidden="true" />
                </Link>
              </div>
            </div>
          ) : (
            <div className="book-buses" role="radiogroup" aria-labelledby="book-h-bus">
              {options.map(({ trip: t, etaMinutes, isNext }) => {
                const checked = effectiveTripId === t.trip_id;
                const etaText = formatEta(etaMinutes);
                return (
                  <label key={t.trip_id} className={`book-bus ${checked ? "is-selected" : ""}`}>
                    <input
                      type="radio"
                      name="book-trip"
                      className="book-bus__input"
                      value={t.trip_id}
                      checked={checked}
                      onChange={() => selectTrip(t.trip_id)}
                      aria-label={`${t.bus_label}, ${etaText} to ${boardStop?.name ?? "your stop"}${isNext ? ", next bus" : ""}`}
                    />
                    <span className="book-bus__icon" aria-hidden="true">
                      <Bus size={18} />
                    </span>
                    <span className="book-bus__body">
                      <span className="book-bus__row">
                        <span className="book-bus__label">{t.bus_label}</span>
                        <span className="book-bus__eta">
                          {etaText}
                          {isNext && <span className="book-bus__badge">Next</span>}
                        </span>
                      </span>
                      <span className="book-bus__meta">
                        <CrowdingPill crowding={t.crowding} occupancyPercent={t.occupancy_percent} />
                        <span className="book-bus__to">to {boardStop?.name ?? "your stop"}</span>
                      </span>
                    </span>
                    <span className="book-bus__radio" aria-hidden="true" />
                  </label>
                );
              })}
            </div>
          )}
          {paused.length > 0 && (
            <p className="notice notice--amber book-bus__pause" role="status">
              <Info size={15} aria-hidden="true" />
              <span>
                {paused.length === 1 ? "1 bus" : `${paused.length} buses`} on this route{" "}
                {paused.length === 1 ? "is" : "are"} paused and not taking new passes right now.
              </span>
            </p>
          )}
          {trip && selectedOption && boardStop && (
            <div className="book-bus__note">
              <ShieldCheck size={15} aria-hidden="true" />
              <span>
                Your pass will show on <strong>{trip.bus_label}</strong>'s list for the driver, boarding at{" "}
                <strong>{boardStop.name}</strong>. Demo: buses are simulated and ETAs are estimates.
              </span>
            </div>
          )}
        </section>

        {/* 5 — pay with credits */}
        <section className="card book-step book-pay" aria-labelledby="book-h-pay">
          <StepHead id="book-h-pay" n={5} title="Pay with credits" hint="Use the demo credits in your wallet." pay />
          {!wallet && walletLoading && (
            <div className="book-pay__loading" aria-busy="true" aria-label="Loading your wallet">
              <Skeleton height={54} radius={14} />
              <div style={{ height: 10 }} />
              <Skeleton height={74} radius={14} />
              <div style={{ height: 10 }} />
              <Skeleton height={52} radius={14} width="64%" />
            </div>
          )}
          {!wallet && !walletLoading && (
            <ErrorState
              title="We couldn't load your wallet"
              message={walletError?.message || "Check your connection and try again."}
              onRetry={() => void refreshWallet()}
            />
          )}
          {wallet && (
            <>
              <div className="book-wallet">
                <span className="book-wallet__icon" aria-hidden="true">
                  <WalletIcon size={17} />
                </span>
                <div className="grow">
                  <div className="book-wallet__label">Wallet balance</div>
                  <div className="book-wallet__value">
                    {formatCredits(wallet.credits)} <span>{formatRand(wallet.credits)}</span>
                  </div>
                </div>
                <Link to="/wallet" className="book-wallet__link">
                  Wallet <ChevronRight size={14} aria-hidden="true" />
                </Link>
              </div>

              <dl className="book-fare">
                <div className="book-fare__row">
                  <dt>
                    {formatCredits(unitFare)} × {passengers} {passengers === 1 ? "passenger" : "passengers"}
                  </dt>
                  <dd>{formatCredits(total)}</dd>
                </div>
                <div className="book-fare__row book-fare__row--total">
                  <dt>Total</dt>
                  <dd>
                    <strong>{formatCredits(total)}</strong> <span>{formatRand(total)}</span>
                  </dd>
                </div>
                <div className="book-fare__row book-fare__row--after">
                  <dt>Balance after payment</dt>
                  <dd>
                    {sufficient ? (
                      formatCredits(Math.max(0, (balance ?? 0) - total))
                    ) : (
                      <span className="text-danger">Short by {formatCredits(total - (balance ?? 0))}</span>
                    )}
                  </dd>
                </div>
              </dl>

              {addedMsg && (
                <p className="success-text book-added" role="status">
                  <CircleCheck size={15} aria-hidden="true" /> {addedMsg}
                </p>
              )}

              <div className="book-pin" ref={payRef}>
                {needPinSetup ? (
                  <>
                    <div className="book-pin__title">
                      <LockKeyhole size={15} aria-hidden="true" />
                      <span>Set your 4-digit PIN</span>
                    </div>
                    <div className="book-pin__grid">
                      <div className="field">
                        <label className="label" htmlFor="book-pin">
                          Choose a PIN
                        </label>
                        <input
                          ref={pinRef}
                          id="book-pin"
                          name="book-new-pin"
                          className="input book-pin__input"
                          type="password"
                          inputMode="numeric"
                          pattern="[0-9]*"
                          maxLength={4}
                          autoComplete="off"
                          placeholder="••••"
                          value={pin}
                          onChange={(e) => handlePinChange(e.target.value, "pin")}
                          onKeyDown={onPinKeyDown}
                          aria-invalid={pinError ? true : undefined}
                          aria-describedby="book-pin-help"
                        />
                      </div>
                      <div className="field">
                        <label className="label" htmlFor="book-pin-confirm">
                          Confirm PIN
                        </label>
                        <input
                          ref={confirmRef}
                          id="book-pin-confirm"
                          name="book-confirm-pin"
                          className="input book-pin__input"
                          type="password"
                          inputMode="numeric"
                          pattern="[0-9]*"
                          maxLength={4}
                          autoComplete="off"
                          placeholder="••••"
                          value={confirmPin}
                          onChange={(e) => handlePinChange(e.target.value, "confirm")}
                          onKeyDown={onPinKeyDown}
                          aria-invalid={pinError ? true : undefined}
                          aria-describedby="book-pin-help"
                        />
                      </div>
                    </div>
                    <p id="book-pin-help" className="help">
                      Your PIN protects payments on this device. It's not a login.
                    </p>
                  </>
                ) : (
                  <>
                    <div className="field">
                      <label className="label book-pin__label" htmlFor="book-pin">
                        <LockKeyhole size={14} aria-hidden="true" /> Your 4-digit PIN
                      </label>
                      <input
                        ref={pinRef}
                        id="book-pin"
                        name="book-pin"
                        className="input book-pin__input book-pin__input--single"
                        type="password"
                        inputMode="numeric"
                        pattern="[0-9]*"
                        maxLength={4}
                        autoComplete="off"
                        placeholder="••••"
                        value={pin}
                        onChange={(e) => handlePinChange(e.target.value, "pin")}
                        onKeyDown={onPinKeyDown}
                        aria-invalid={pinError ? true : undefined}
                        aria-describedby="book-pin-help"
                      />
                    </div>
                    <p id="book-pin-help" className="help">
                      Your PIN protects payments on this device. It's not a login.
                    </p>
                  </>
                )}
                {pinError && (
                  <p className="error-text book-pin__error" role="alert">
                    <CircleAlert size={15} aria-hidden="true" />
                    <span>{pinError}</span>
                  </p>
                )}
              </div>

              {insufficient && (
                <div className="book-topup" role="group" aria-label="Add demo credits">
                  <div className="book-topup__head">
                    <span className="book-topup__icon" aria-hidden="true">
                      <Plus size={15} />
                    </span>
                    <div>
                      <div className="book-topup__title">Not enough credits yet</div>
                      <div className="book-topup__text">Add demo credits to pay for this pass — it takes a second.</div>
                    </div>
                  </div>
                  <div className="book-topup__btns">
                    {TOPUPS.map((amount) => (
                      <Button
                        key={amount}
                        variant="secondary"
                        size="sm"
                        onClick={() => void handleTopUp(amount)}
                        loading={topUpLoading === amount}
                        disabled={topUpLoading !== null}
                        aria-label={`Add ${amount} demo credits`}
                      >
                        +{amount} credits
                      </Button>
                    ))}
                  </div>
                  <p className="help">Demo top-up — no real payment. Credits are added instantly.</p>
                  {topupError && (
                    <p className="error-text" role="alert">
                      <CircleAlert size={15} aria-hidden="true" />
                      <span>{topupError}</span>
                    </p>
                  )}
                </div>
              )}

              {quoteError && !payError && (
                <p className="notice notice--amber book-quote-warn" role="status">
                  <Info size={15} aria-hidden="true" />
                  <span>We couldn't confirm this fare with the server right now. You can still try to pay — the server checks the price before charging.</span>
                </p>
              )}

              {payError && (
                <div className="book-error" role="alert">
                  <CircleAlert size={17} aria-hidden="true" />
                  <div className="grow">
                    <div className="book-error__title">{payErrorTitle(payError.code)}</div>
                    <p className="book-error__text">{payError.message}</p>
                    {payError.code === "NETWORK" && (
                      <button type="button" className="book-error__retry" onClick={() => void handlePay()}>
                        Try payment again
                      </button>
                    )}
                  </div>
                </div>
              )}

              <p className="book-pay__demo">
                <ShieldCheck size={14} aria-hidden="true" />
                <span>Demo payment — no real money is charged.</span>
              </p>
            </>
          )}
        </section>
      </div>

      <div className="book-fineprint">
        <Ticket size={16} aria-hidden="true" />
        <p>
          <strong>This is a boarding pass, not a reserved seat.</strong> It's for the bus you chose above. If the bus
          is full you may stand when the operator allows it — show your code to the driver when you board.
        </p>
      </div>

      <div className="book-foot" role="region" aria-label="Payment summary">
        <div className="book-foot__row">
          <div className="book-foot__total">
            <span className="book-foot__label">Total</span>
            <span className="book-foot__amount">{formatCredits(total)}</span>
          </div>
          <Button
            variant="primary"
            size="lg"
            className="book-foot__cta"
            onClick={() => void handlePay()}
            loading={paying}
            disabled={!canPay}
            icon={!paying ? <LockKeyhole size={17} aria-hidden="true" /> : undefined}
          >
            {payLabel}
          </Button>
        </div>
        <p className="book-foot__note">Demo payment — no real money is charged.</p>
      </div>
    </div>
  );
}
