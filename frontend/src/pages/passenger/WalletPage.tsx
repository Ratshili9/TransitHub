import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent as ReactKeyboardEvent, ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  Clock,
  Info,
  LockKeyhole,
  Plus,
  ReceiptText,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Ticket,
  Undo2,
  WifiOff,
} from "lucide-react";
import { api, ApiError } from "../../lib/api";
import type { Transaction } from "../../lib/types";
import { useDocumentTitle, useNow } from "../../lib/hooks";
import { useWallet } from "../../lib/wallet";
import {
  formatCredits,
  formatDateShort,
  formatDateTime,
  formatNumber,
  formatRand,
  formatRelative,
  formatTime,
  passStatusInfo,
  plural,
} from "../../lib/format";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Logo,
  RouteBadge,
  Sheet,
  Skeleton,
  Spinner,
} from "../../components/ui";
import "./WalletPage.css";

const TOPUPS = [20, 50, 100] as const;
const TX_LIMIT = 8;

type PinField = "current" | "new" | "confirm";

function txMeta(type: Transaction["type"]): { icon: ReactNode; tone: string; label: string } {
  switch (type) {
    case "welcome":
      return { icon: <Sparkles size={17} />, tone: "welcome", label: "Welcome credits" };
    case "topup":
      return { icon: <Plus size={17} />, tone: "topup", label: "Demo top-up" };
    case "refund":
      return { icon: <Undo2 size={17} />, tone: "refund", label: "Refund" };
    case "fare":
    default:
      return { icon: <Ticket size={17} />, tone: "fare", label: "Pass payment" };
  }
}

function WalletSkeleton() {
  return (
    <div aria-busy="true">
      <div className="wallet-head">
        <div className="grow">
          <Skeleton width={86} height={11} />
          <div style={{ height: 8 }} />
          <Skeleton width={120} height={28} radius={8} />
        </div>
        <Skeleton width={104} height={30} radius={999} />
      </div>
      <div className="wallet-skel-hero">
        <Skeleton width={110} height={24} radius={8} />
        <div style={{ height: 30 }} />
        <Skeleton width={120} height={12} />
        <div style={{ height: 10 }} />
        <Skeleton width={190} height={44} radius={12} />
        <div style={{ height: 12 }} />
        <Skeleton width={170} height={14} />
        <div style={{ height: 30 }} />
        <Skeleton width="70%" height={18} />
      </div>
      <div className="wallet-skel-row">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} height={92} radius={18} />
        ))}
      </div>
      <Skeleton height={132} radius={22} />
      <div style={{ height: 16 }} />
      <Skeleton height={96} radius={18} />
    </div>
  );
}

export default function WalletPage() {
  useDocumentTitle("Wallet");
  const { wallet, loading, error, refresh, setWallet } = useWallet();
  const now = useNow(30000);

  const [topUpAmount, setTopUpAmount] = useState<number | null>(null);
  const [topUpMsg, setTopUpMsg] = useState<string | null>(null);
  const [topUpError, setTopUpError] = useState<string | null>(null);
  const [showAllTx, setShowAllTx] = useState(false);

  const [pinSheetOpen, setPinSheetOpen] = useState(false);
  const [currentPin, setCurrentPin] = useState("");
  const [newPin, setNewPin] = useState("");
  const [confirmPin, setConfirmPin] = useState("");
  const [pinSaving, setPinSaving] = useState(false);
  const pinSavingRef = useRef(false);
  const [pinError, setPinError] = useState<string | null>(null);
  const [pinFieldError, setPinFieldError] = useState<PinField | null>(null);
  const [pinSavedMsg, setPinSavedMsg] = useState<string | null>(null);
  const currentRef = useRef<HTMLInputElement>(null);
  const newRef = useRef<HTMLInputElement>(null);
  const confirmRef = useRef<HTMLInputElement>(null);

  /* Stay fresh on mount (top-ups / cancels may have happened on other screens). */
  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function handleTopUp(amount: number) {
    if (topUpAmount !== null) return;
    setTopUpAmount(amount);
    setTopUpError(null);
    setTopUpMsg(null);
    try {
      const res = await api.topup(amount);
      setWallet(res.wallet);
      setTopUpMsg(`Added ${amount} demo credits — you now have ${formatCredits(res.wallet.credits)}.`);
    } catch (e) {
      const err = e instanceof ApiError ? e : null;
      setTopUpError(
        err?.code === "NETWORK"
          ? "We couldn't reach TransitHub to add credits. Check your connection and try again."
          : (err?.message ?? "We couldn't add demo credits right now. Please try again.")
      );
    } finally {
      setTopUpAmount(null);
    }
  }

  /* ---- PIN sheet ---- */
  function focusField(which: PinField) {
    window.setTimeout(() => {
      const el = which === "current" ? currentRef.current : which === "new" ? newRef.current : confirmRef.current;
      el?.focus();
    }, 40);
  }

  function openPinSheet() {
    setCurrentPin("");
    setNewPin("");
    setConfirmPin("");
    setPinError(null);
    setPinFieldError(null);
    setPinSheetOpen(true);
    window.setTimeout(() => {
      const changing = Boolean(wallet?.pin_set);
      (changing ? currentRef : newRef).current?.focus();
    }, 160);
  }

  function closePinSheet() {
    if (pinSavingRef.current) return;
    setPinSheetOpen(false);
    setPinError(null);
    setPinFieldError(null);
  }

  function handlePinInput(which: PinField, raw: string) {
    const digits = raw.replace(/\D/g, "").slice(0, 4);
    if (which === "current") setCurrentPin(digits);
    else if (which === "new") setNewPin(digits);
    else setConfirmPin(digits);
    if (pinError) setPinError(null);
    if (pinFieldError) setPinFieldError(null);
  }

  function onSheetKeyDown(e: ReactKeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter") {
      e.preventDefault();
      void submitPin();
    }
  }

  async function submitPin() {
    if (pinSavingRef.current || !wallet) return;
    const changing = Boolean(wallet.pin_set);

    if (changing && !/^\d{4}$/.test(currentPin)) {
      setPinError("Enter your current 4-digit PIN.");
      setPinFieldError("current");
      focusField("current");
      return;
    }
    if (!/^\d{4}$/.test(newPin)) {
      setPinError(changing ? "Choose a new 4-digit PIN (numbers only)." : "Choose a 4-digit PIN (numbers only).");
      setPinFieldError("new");
      focusField("new");
      return;
    }
    if (newPin !== confirmPin) {
      setPinError("Those PINs don't match. Try again.");
      setPinFieldError("confirm");
      focusField("confirm");
      return;
    }

    pinSavingRef.current = true;
    setPinSaving(true);
    setPinError(null);
    setPinFieldError(null);
    try {
      await api.setPin(newPin, changing ? currentPin : undefined);
      const fresh = await refresh();
      if (!fresh) {
        /* The PIN was saved even if the refresh failed — keep the header in sync. */
        setWallet({ ...wallet, pin_set: true });
      }
      setPinSheetOpen(false);
      setPinSavedMsg(changing ? "PIN updated. Use your new PIN when you pay." : "PIN set. You're ready to pay with credits.");
    } catch (e) {
      const err = e instanceof ApiError ? e : null;
      if (err?.code === "INVALID_PIN") {
        setCurrentPin("");
        setPinError("That current PIN doesn't match. Try again.");
        setPinFieldError("current");
        focusField("current");
      } else if (err?.code === "PIN_REQUIRED") {
        setCurrentPin("");
        if (!changing) {
          const fresh = await refresh();
          if (fresh?.pin_set) {
            setPinError("A PIN is already set on this wallet. Enter your current PIN to change it.");
            setPinFieldError("current");
            focusField("current");
            return;
          }
        }
        setPinError("Enter your current PIN to change it.");
        setPinFieldError("current");
        focusField("current");
      } else if (err?.code === "NETWORK" || err?.status === 0) {
        setPinError("We couldn't reach TransitHub to save your PIN. Check your connection and try again.");
      } else if (err?.code === "VALIDATION") {
        setPinError("Your PIN must be exactly 4 digits (numbers only).");
        setPinFieldError("new");
        focusField("new");
      } else {
        setPinError(err?.message || "We couldn't save your PIN right now. Please try again.");
      }
    } finally {
      pinSavingRef.current = false;
      setPinSaving(false);
    }
  }

  /* ---- page states ---- */
  if (!wallet) {
    if (loading || !error) {
      return (
        <div className="page wallet-page">
          <WalletSkeleton />
        </div>
      );
    }
    return (
      <div className="page wallet-page">
        <header className="wallet-head">
          <div className="grow">
            <div className="eyebrow">Your wallet</div>
            <h1 className="wallet-title">Wallet</h1>
          </div>
        </header>
        <Card className="wallet-state">
          <ErrorState
            title="We couldn't load your wallet"
            message={error.message || "Check your connection and try again."}
            onRetry={() => void refresh()}
          />
        </Card>
      </div>
    );
  }

  const activePass = wallet.active_pass;
  const activeInfo = activePass ? passStatusInfo(activePass.status) : null;
  const transactions = wallet.transactions;
  const visibleTx = showAllTx ? transactions : transactions.slice(0, TX_LIMIT);
  const hiddenCount = transactions.length - TX_LIMIT;

  return (
    <div className="page wallet-page">
      <header className="wallet-head">
        <div className="grow">
          <div className="eyebrow">Your wallet</div>
          <h1 className="wallet-title">Wallet</h1>
        </div>
        <span className="wallet-head__chip">
          <ShieldCheck size={14} aria-hidden="true" /> Demo credits
        </span>
      </header>

      {error && (
        <div className="wallet-stale" role="status">
          <WifiOff size={14} aria-hidden="true" />
          <span className="grow">We couldn't refresh your wallet just now — showing the last known balance.</span>
          <button type="button" onClick={() => void refresh()}>
            Retry
          </button>
        </div>
      )}

      {/* ---------- Balance hero ---------- */}
      <section className="wallet-hero" aria-label="Wallet balance">
        <div className="wallet-hero__deco" aria-hidden="true">
          <svg viewBox="0 0 360 240" fill="none" preserveAspectRatio="xMidYMid slice">
            <path
              d="M-30 196 C 40 138, 96 214, 168 158 S 268 52, 410 100"
              stroke="currentColor"
              strokeWidth="2"
              strokeDasharray="2 8"
              strokeLinecap="round"
              opacity="0.42"
            />
            <path
              d="M-10 232 C 82 178, 130 242, 224 184 S 330 88, 430 128"
              stroke="currentColor"
              strokeWidth="12"
              strokeLinecap="round"
              opacity="0.07"
            />
            <circle cx="168" cy="158" r="4.5" fill="currentColor" opacity="0.6" />
            <circle cx="300" cy="72" r="7" fill="var(--amber)" opacity="0.95" />
            <circle cx="300" cy="72" r="13" stroke="var(--amber)" strokeWidth="2" opacity="0.35" />
          </svg>
        </div>
        <div className="wallet-hero__top">
          <Logo light size={24} to={null} />
          <span className="wallet-hero__tag">DEMO WALLET</span>
        </div>
        <div className="wallet-hero__label">Available credits</div>
        <div className="wallet-hero__balance">
          <span className="wallet-hero__num">{formatNumber(wallet.credits)}</span>
          <span className="wallet-hero__unit">credits</span>
        </div>
        <div className="wallet-hero__rand">
          {formatRand(wallet.credits)} <span aria-hidden="true">·</span> 1 credit = R1
        </div>
        <div className="wallet-hero__foot">
          <span className="wallet-hero__device">
            <Smartphone size={13} aria-hidden="true" /> Device wallet · no login needed
          </span>
          <span className="wallet-hero__demo">Demo credits only</span>
        </div>
      </section>

      {/* ---------- Top up ---------- */}
      <section className="wallet-section" aria-labelledby="wallet-topup-title">
        <div className="section-head">
          <h2 className="section-title" id="wallet-topup-title">
            Top up demo credits
          </h2>
          <span className="wallet-demo-badge">
            <Info size={11} aria-hidden="true" /> Demo
          </span>
        </div>
        <p className="wallet-section__sub">
          Need more for a group or a longer trip? Add demo credits instantly — no card, no real payment.
        </p>
        <div className="wallet-topup" role="group" aria-label="Add demo credits">
          {TOPUPS.map((amount) => {
            const busy = topUpAmount === amount;
            return (
              <button
                key={amount}
                type="button"
                className="wallet-topup__btn"
                onClick={() => void handleTopUp(amount)}
                disabled={topUpAmount !== null}
                aria-label={`Add ${amount} demo credits. No real payment.`}
                aria-busy={busy || undefined}
              >
                <span className="wallet-topup__plus" aria-hidden="true">
                  {busy ? <Spinner size={16} /> : <Plus size={16} />}
                </span>
                <span className="wallet-topup__amount">+{amount}</span>
                <span className="wallet-topup__unit">credits</span>
                <span className="wallet-topup__rand">{formatRand(amount)}</span>
              </button>
            );
          })}
        </div>
        <p className="wallet-topup__note">
          <Info size={13} aria-hidden="true" />
          <span>
            <strong>Demo top-up</strong> — no real payment is taken. Credits are added instantly; 1 credit = R1 for easy
            maths.
          </span>
        </p>
        {topUpMsg && !topUpError && (
          <p className="success-text wallet-msg" role="status">
            <CircleCheck size={15} aria-hidden="true" /> {topUpMsg}
          </p>
        )}
        {topUpError && (
          <p className="error-text wallet-msg" role="alert">
            <CircleAlert size={15} aria-hidden="true" /> {topUpError}
          </p>
        )}
      </section>

      {/* ---------- PIN ---------- */}
      <section className="wallet-pin" aria-labelledby="wallet-pin-title">
        <div className="wallet-pin__icon" aria-hidden="true">
          <LockKeyhole size={20} />
        </div>
        <div className="grow">
          <div className="wallet-pin__head">
            <h2 className="wallet-pin__title" id="wallet-pin-title">
              Payment PIN
            </h2>
            <Badge
              tone={wallet.pin_set ? "green" : "amber"}
              icon={wallet.pin_set ? <ShieldCheck size={12} aria-hidden="true" /> : <ShieldAlert size={12} aria-hidden="true" />}
            >
              {wallet.pin_set ? "PIN set" : "Not set yet"}
            </Badge>
          </div>
          <p className="wallet-pin__text">
            {wallet.pin_set
              ? "Your 4-digit PIN is set. You'll enter it each time you buy a pass on this device."
              : "Set a 4-digit PIN before you buy your first pass. It protects payments on this device — it's not a login."}
          </p>
          {pinSavedMsg && (
            <p className="success-text wallet-msg" role="status">
              <CircleCheck size={15} aria-hidden="true" /> {pinSavedMsg}
            </p>
          )}
          <Button
            variant={wallet.pin_set ? "secondary" : "primary"}
            size="md"
            className="wallet-pin__btn"
            icon={<LockKeyhole size={15} aria-hidden="true" />}
            onClick={openPinSheet}
          >
            {wallet.pin_set ? "Change PIN" : "Set PIN"}
          </Button>
        </div>
      </section>

      {/* ---------- Active pass ---------- */}
      {activePass && activeInfo && (
        <section className="wallet-section" aria-labelledby="wallet-active-title">
          <div className="section-head">
            <h2 className="section-title" id="wallet-active-title">
              {activePass.status === "boarded" ? "You're on board" : "Your active pass"}
            </h2>
            <Link to={`/pass/${activePass.id}`} className="section-link">
              Open pass <ChevronRight size={14} aria-hidden="true" />
            </Link>
          </div>
          <Link to={`/pass/${activePass.id}`} className="wallet-active" aria-label={`Open boarding pass ${activePass.reference}`}>
            <span className="wallet-active__deco" aria-hidden="true">
              <svg viewBox="0 0 360 220" fill="none" preserveAspectRatio="xMidYMid slice">
                <path
                  d="M-20 188 C 50 130, 100 204, 172 150 S 270 48, 410 96"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeDasharray="2 8"
                  strokeLinecap="round"
                  opacity="0.4"
                />
                <circle cx="298" cy="70" r="7" fill="var(--amber)" opacity="0.95" />
                <circle cx="298" cy="70" r="13" stroke="var(--amber)" strokeWidth="2" opacity="0.35" />
              </svg>
            </span>
            <span className="wallet-active__top">
              <span className="wallet-active__eyebrow">
                <Ticket size={14} aria-hidden="true" /> Demo boarding pass
              </span>
              <span className={`wallet-active__status wallet-active__status--${activeInfo.tone}`}>{activeInfo.label}</span>
            </span>
            <span className="wallet-active__route">
              <RouteBadge code={activePass.route_code} color={activePass.route_color} />
              <span className="wallet-active__name">{activePass.route_name}</span>
            </span>
            <span className="wallet-active__stops">
              <span className="wallet-active__stop">
                <small>Get on at</small>
                <strong>{activePass.boarding_stop_name}</strong>
              </span>
              <ArrowRight size={15} aria-hidden="true" className="wallet-active__arrow" />
              <span className="wallet-active__stop wallet-active__stop--to">
                <small>Get off at</small>
                <strong>{activePass.alighting_stop_name}</strong>
              </span>
            </span>
            <span className="wallet-active__foot">
              <span className="wallet-active__code">
                <small>Show the driver</small>
                <strong>{activePass.boarding_code.split("").join(" ")}</strong>
              </span>
              <span className="wallet-active__cta">
                Open boarding pass <ChevronRight size={15} aria-hidden="true" />
              </span>
            </span>
          </Link>
        </section>
      )}

      {/* ---------- Pass history ---------- */}
      <section className="wallet-section" aria-labelledby="wallet-history-title">
        <div className="section-head">
          <h2 className="section-title" id="wallet-history-title">
            Pass history
          </h2>
          {wallet.passes.length > 0 && <span className="wallet-count">{wallet.passes.length}</span>}
        </div>
        {wallet.passes.length === 0 ? (
          <Card className="wallet-empty">
            <EmptyState
              icon={<Ticket size={24} aria-hidden="true" />}
              title="No passes yet"
              description="When you buy a boarding pass it'll show up here, with your boarding code and trip details."
              action={
                <Link to="/routes" className="btn btn--primary">
                  Find a bus
                </Link>
              }
            />
          </Card>
        ) : (
          <ul className="wallet-history">
            {wallet.passes.map((p) => {
              const info = passStatusInfo(p.status);
              return (
                <li key={p.id}>
                  <Link to={`/pass/${p.id}`} className="wallet-history__item" aria-label={`View pass ${p.reference}, ${p.route_code} ${p.route_name}, ${info.label}`}>
                    <span className="wallet-history__badge">
                      <RouteBadge code={p.route_code} color={p.route_color} />
                    </span>
                    <span className="wallet-history__body">
                      <span className="wallet-history__top">
                        <span className="wallet-history__route">{p.route_name}</span>
                        <Badge tone={info.tone} dot>
                          {info.label}
                        </Badge>
                      </span>
                      <span className="wallet-history__stops">
                        <span>{p.boarding_stop_name}</span>
                        <ArrowRight size={11} aria-hidden="true" />
                        <span>{p.alighting_stop_name}</span>
                      </span>
                      <span className="wallet-history__meta">
                        <span>{plural(p.passengers, "passenger")}</span>
                        <span className="wallet-history__dot" aria-hidden="true">
                          ·
                        </span>
                        <span>
                          {formatDateShort(p.created_at)}, {formatTime(p.created_at)}
                        </span>
                        <span className="wallet-history__dot" aria-hidden="true">
                          ·
                        </span>
                        <span>{formatCredits(p.total_credits)}</span>
                      </span>
                    </span>
                    <ChevronRight size={17} aria-hidden="true" className="wallet-history__chev" />
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {/* ---------- Transactions ---------- */}
      <section className="wallet-section" aria-labelledby="wallet-tx-title">
        <div className="section-head">
          <h2 className="section-title" id="wallet-tx-title">
            Transactions
          </h2>
          {transactions.length > 0 && <span className="wallet-count">{transactions.length}</span>}
        </div>
        {transactions.length === 0 ? (
          <Card className="wallet-empty">
            <EmptyState
              icon={<ReceiptText size={24} aria-hidden="true" />}
              title="No transactions yet"
              description="Top-ups, pass payments and refunds will show up here."
            />
          </Card>
        ) : (
          <>
            <ul className="wallet-tx">
              {visibleTx.map((t) => {
                const meta = txMeta(t.type);
                const positive = t.amount_credits >= 0;
                return (
                  <li key={t.id} className="wallet-tx__item">
                    <span className={`wallet-tx__icon wallet-tx__icon--${meta.tone}`} aria-hidden="true">
                      {meta.icon}
                    </span>
                    <span className="wallet-tx__body">
                      <span className="wallet-tx__desc">{t.description}</span>
                      <span className="wallet-tx__time">
                        <span title={formatDateTime(t.created_at)}>{formatRelative(t.created_at, now)}</span>
                        <span className="wallet-tx__dot" aria-hidden="true">
                          ·
                        </span>
                        <span>{formatDateTime(t.created_at)}</span>
                        <span className="wallet-tx__type">· {meta.label}</span>
                      </span>
                    </span>
                    <span className={`wallet-tx__amount ${positive ? "is-plus" : "is-minus"}`}>
                      <span className="wallet-tx__num">
                        {positive ? "+" : "−"}
                        {formatNumber(Math.abs(t.amount_credits))}
                      </span>
                      <small>credits</small>
                      <span className="sr-only">{positive ? "added to wallet" : "paid from wallet"}</span>
                    </span>
                  </li>
                );
              })}
            </ul>
            {transactions.length > TX_LIMIT && (
              <button
                type="button"
                className="wallet-tx__more"
                onClick={() => setShowAllTx((v) => !v)}
                aria-expanded={showAllTx}
              >
                {showAllTx ? "Show fewer" : `Show all ${transactions.length} transactions`}
                <ChevronDown size={16} aria-hidden="true" className={showAllTx ? "is-open" : ""} />
              </button>
            )}
            {!showAllTx && hiddenCount > 0 && (
              <p className="wallet-tx__hint">Showing the {TX_LIMIT} most recent transactions</p>
            )}
          </>
        )}
      </section>

      <div className="wallet-demo-note">
        <Info size={15} aria-hidden="true" />
        <p>
          <strong>About demo credits.</strong> 1 credit = R1 for easy maths, but these are simulated credits — no real
          money is charged, held or refunded. Your wallet lives only on this device and needs no login.
        </p>
      </div>

      <div className="wallet-foot-brand">
        <Logo size={22} />
        <span>Buses, made easy.</span>
      </div>

      {/* ---------- PIN sheet ---------- */}
      <Sheet
        open={pinSheetOpen}
        onClose={closePinSheet}
        title={wallet.pin_set ? "Change your PIN" : "Set your PIN"}
        footer={
          <>
            <Button variant="secondary" onClick={closePinSheet} disabled={pinSaving}>
              Cancel
            </Button>
            <Button variant="primary" onClick={() => void submitPin()} loading={pinSaving}>
              {pinSaving ? "Saving…" : wallet.pin_set ? "Save new PIN" : "Set PIN"}
            </Button>
          </>
        }
      >
        <div className="wallet-pin-sheet">
          <div className="wallet-pin-sheet__intro">
            <span className="wallet-pin-sheet__icon" aria-hidden="true">
              <LockKeyhole size={18} />
            </span>
            <p>
              Your PIN protects payments on this device. It's not a login — there's no account or password, just this
              4-digit PIN.
            </p>
          </div>

          {wallet.pin_set && (
            <div className="field">
              <label className="label" htmlFor="wallet-current-pin">
                Current PIN
              </label>
              <input
                ref={currentRef}
                id="wallet-current-pin"
                name="wallet-current-pin"
                className="input wallet-pin-input"
                type="password"
                inputMode="numeric"
                pattern="[0-9]*"
                maxLength={4}
                autoComplete="off"
                placeholder="••••"
                value={currentPin}
                onChange={(e) => handlePinInput("current", e.target.value)}
                onKeyDown={onSheetKeyDown}
                aria-invalid={pinFieldError === "current" ? true : undefined}
              />
            </div>
          )}

          <div className="wallet-pin-sheet__grid">
            <div className="field">
              <label className="label" htmlFor="wallet-new-pin">
                {wallet.pin_set ? "New PIN" : "Choose a PIN"}
              </label>
              <input
                ref={newRef}
                id="wallet-new-pin"
                name="wallet-new-pin"
                className="input wallet-pin-input"
                type="password"
                inputMode="numeric"
                pattern="[0-9]*"
                maxLength={4}
                autoComplete="off"
                placeholder="••••"
                value={newPin}
                onChange={(e) => handlePinInput("new", e.target.value)}
                onKeyDown={onSheetKeyDown}
                aria-invalid={pinFieldError === "new" ? true : undefined}
              />
            </div>
            <div className="field">
              <label className="label" htmlFor="wallet-confirm-pin">
                Confirm PIN
              </label>
              <input
                ref={confirmRef}
                id="wallet-confirm-pin"
                name="wallet-confirm-pin"
                className="input wallet-pin-input"
                type="password"
                inputMode="numeric"
                pattern="[0-9]*"
                maxLength={4}
                autoComplete="off"
                placeholder="••••"
                value={confirmPin}
                onChange={(e) => handlePinInput("confirm", e.target.value)}
                onKeyDown={onSheetKeyDown}
                aria-invalid={pinFieldError === "confirm" ? true : undefined}
              />
            </div>
          </div>

          {pinError && (
            <p className="error-text wallet-pin-sheet__error" role="alert">
              <CircleAlert size={15} aria-hidden="true" />
              <span>{pinError}</span>
            </p>
          )}

          <p className="help wallet-pin-sheet__help">
            Use 4 digits you'll remember. If you forget your PIN, you can reset this device from Profile to start a
            fresh demo wallet.
          </p>
        </div>
      </Sheet>
    </div>
  );
}
