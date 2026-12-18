import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent as ReactKeyboardEvent } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BellRing,
  BookOpen,
  BusFront,
  Check,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  Info,
  Languages,
  LayoutDashboard,
  MapPin,
  RotateCcw,
  ShieldCheck,
  Type,
  Wallet as WalletIcon,
  WifiOff,
} from "lucide-react";
import { api, ApiError } from "../../lib/api";
import { useDocumentTitle } from "../../lib/hooks";
import { useWallet } from "../../lib/wallet";
import { useLargeText } from "../../lib/prefs";
import { resetDevice } from "../../lib/device";
import { formatCredits, formatRand, plural } from "../../lib/format";
import { Button, Card, ErrorState, Logo, Sheet, Skeleton } from "../../components/ui";
import "./ProfilePage.css";

const MAX_NAME = 40;

export default function ProfilePage() {
  useDocumentTitle("Profile");
  const { wallet, loading, error, refresh, setWallet } = useWallet();
  const { large, setLarge } = useLargeText();

  const [name, setName] = useState("");
  const [nameInit, setNameInit] = useState(false);
  const [savingName, setSavingName] = useState(false);
  const savingNameRef = useRef(false);
  const [nameError, setNameError] = useState<string | null>(null);
  const [nameMsg, setNameMsg] = useState<string | null>(null);
  const nameRef = useRef<HTMLInputElement>(null);

  const [resetOpen, setResetOpen] = useState(false);
  const [resetting, setResetting] = useState(false);
  const resettingRef = useRef(false);

  /* Pull fresh wallet details on mount. */
  useEffect(() => {
    void refresh();
  }, [refresh]);

  /* Seed the editable name once the wallet arrives. */
  useEffect(() => {
    if (wallet && !nameInit) {
      setName(wallet.display_name);
      setNameInit(true);
    }
  }, [wallet, nameInit]);

  function handleNameChange(value: string) {
    setName(value);
    if (nameError) setNameError(null);
    if (nameMsg) setNameMsg(null);
  }

  async function saveName() {
    if (savingNameRef.current || !wallet) return;
    const trimmed = name.trim();
    if (trimmed.length < 1) {
      setNameError("Enter a name so we know what to call you.");
      nameRef.current?.focus();
      return;
    }
    if (trimmed.length > MAX_NAME) {
      setNameError(`Names can be up to ${MAX_NAME} characters.`);
      nameRef.current?.focus();
      return;
    }
    savingNameRef.current = true;
    setSavingName(true);
    setNameError(null);
    setNameMsg(null);
    try {
      const res = await api.updateWalletName(trimmed);
      const fresh = await refresh();
      if (!fresh) setWallet({ ...wallet, display_name: res.display_name });
      setName(res.display_name);
      setNameMsg("Name saved.");
    } catch (e) {
      const err = e instanceof ApiError ? e : null;
      if (err?.code === "NETWORK" || err?.status === 0) {
        setNameError("We couldn't reach TransitHub to save your name. Check your connection and try again.");
      } else if (err?.code === "VALIDATION") {
        setNameError(`Names need to be between 1 and ${MAX_NAME} characters.`);
      } else {
        setNameError(err?.message || "We couldn't save your name right now. Please try again.");
      }
    } finally {
      savingNameRef.current = false;
      setSavingName(false);
    }
  }

  function onNameKeyDown(e: ReactKeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter") {
      e.preventDefault();
      void saveName();
    }
  }

  function openReset() {
    setResetOpen(true);
  }

  function closeReset() {
    if (resettingRef.current) return;
    setResetOpen(false);
  }

  function confirmReset() {
    if (resettingRef.current) return;
    resettingRef.current = true;
    setResetting(true);
    resetDevice();
    window.location.href = "/";
  }

  const initial = (wallet?.display_name ?? "G").trim().charAt(0).toUpperCase() || "G";
  const activePass = wallet?.active_pass ?? null;

  return (
    <div className="page profile-page">
      <header className="profile-head">
        <div className="grow">
          <div className="eyebrow">Limpopo pilot</div>
          <h1 className="profile-title">Profile</h1>
        </div>
        <Link
          to="/wallet"
          className="credits-pill"
          aria-label={wallet ? `Wallet balance ${formatCredits(wallet.credits)}. Open wallet` : "Open wallet"}
        >
          <span className="credits-pill__coin" aria-hidden="true">
            <WalletIcon size={14} />
          </span>
          {wallet ? <span>{formatCredits(wallet.credits)}</span> : <span>Wallet</span>}
        </Link>
      </header>

      {error && wallet && (
        <div className="profile-stale" role="status">
          <WifiOff size={14} aria-hidden="true" />
          <span className="grow">We couldn't refresh your wallet just now — showing your last known details.</span>
          <button type="button" onClick={() => void refresh()}>
            Retry
          </button>
        </div>
      )}

      {/* ---------- Guest header + editable name ---------- */}
      {wallet ? (
        <section className="profile-guest" aria-labelledby="profile-name-label">
          <div className="profile-guest__top">
            <span className="profile-avatar" aria-hidden="true">
              {initial}
              <span className="profile-avatar__ring" />
            </span>
            <div className="grow">
              <div className="profile-guest__hi">Hi, {wallet.display_name}</div>
              <div className="profile-guest__loc">
                <MapPin size={12} aria-hidden="true" /> Polokwane, Limpopo
              </div>
              <div className="profile-guest__sub">
                <ShieldCheck size={13} aria-hidden="true" /> Guest rider · no login needed. Your wallet lives on this device.
              </div>
            </div>
          </div>

          <div className="profile-name">
            <label className="label profile-name__label" htmlFor="profile-name" id="profile-name-label">
              What should we call you?
            </label>
            <div className="profile-name__row">
              <input
                ref={nameRef}
                id="profile-name"
                name="profile-name"
                className="input profile-name__input"
                type="text"
                value={name}
                onChange={(e) => handleNameChange(e.target.value)}
                onKeyDown={onNameKeyDown}
                maxLength={MAX_NAME}
                autoComplete="off"
                placeholder="e.g. Thabo"
                aria-invalid={nameError ? true : undefined}
                aria-describedby="profile-name-help"
              />
              <Button
                variant="primary"
                onClick={() => void saveName()}
                loading={savingName}
                icon={!savingName ? <Check size={16} aria-hidden="true" /> : undefined}
                className="profile-name__save"
              >
                {savingName ? "Saving…" : "Save"}
              </Button>
            </div>
            <p id="profile-name-help" className="help profile-name__help">
              1–{MAX_NAME} characters. This name only shows on this device — it's not an account.
            </p>
            {nameError && (
              <p className="error-text profile-msg" role="alert">
                <CircleAlert size={15} aria-hidden="true" />
                <span>{nameError}</span>
              </p>
            )}
            {nameMsg && (
              <p className="success-text profile-msg" role="status">
                <CircleCheck size={15} aria-hidden="true" />
                <span>{nameMsg}</span>
              </p>
            )}
          </div>
        </section>
      ) : loading || !error ? (
        <div className="profile-guest" aria-busy="true">
          <div className="profile-guest__top">
            <Skeleton width={62} height={62} radius={999} />
            <div className="grow">
              <Skeleton width="52%" height={19} />
              <div style={{ height: 8 }} />
              <Skeleton width="82%" height={12} />
            </div>
          </div>
          <div style={{ height: 18 }} />
          <Skeleton width="42%" height={13} />
          <div style={{ height: 7 }} />
          <div className="row">
            <div className="grow">
              <Skeleton height={48} radius={12} />
            </div>
            <Skeleton width={86} height={48} radius={999} />
          </div>
        </div>
      ) : (
        <Card className="profile-wallet-error">
          <ErrorState
            title="We couldn't load your wallet"
            message={error?.message || "Check your connection and try again."}
            onRetry={() => void refresh()}
          />
        </Card>
      )}

      {/* ---------- Credits + passes mini card ---------- */}
      {wallet && (
        <Link
          to="/wallet"
          className="profile-stats"
          aria-label={`Wallet: ${formatCredits(wallet.credits)}. ${plural(wallet.passes.length, "pass")} in history. Open wallet`}
        >
          <span className="profile-stats__cell">
            <span className="profile-stats__label">
              <WalletIcon size={12} aria-hidden="true" /> Wallet balance
            </span>
            <span className="profile-stats__value">{formatCredits(wallet.credits)}</span>
            <span className="profile-stats__sub">
              {formatRand(wallet.credits)} · 1 credit = R1
            </span>
          </span>
          <span className="profile-stats__div" aria-hidden="true" />
          <span className="profile-stats__cell profile-stats__cell--passes">
            <span className="profile-stats__label">Passes</span>
            <span className="profile-stats__value">{wallet.passes.length}</span>
            <span className="profile-stats__sub">
              {activePass ? (activePass.status === "boarded" ? "1 on board now" : "1 active now") : "None active"}
            </span>
          </span>
          <span className="profile-stats__chev" aria-hidden="true">
            <ChevronRight size={18} />
          </span>
        </Link>
      )}

      {/* ---------- Accessibility ---------- */}
      <section className="profile-section" aria-labelledby="profile-a11y-title">
        <h2 className="section-title" id="profile-a11y-title">
          Accessibility
        </h2>
        <div className="profile-card">
          <button
            type="button"
            role="switch"
            aria-checked={large}
            className="profile-row profile-toggle"
            onClick={() => setLarge(!large)}
          >
            <span className="profile-row__icon" aria-hidden="true">
              <Type size={19} />
            </span>
            <span className="grow profile-row__text">
              <span className="profile-row__title">Larger text</span>
              <span className="profile-row__desc">
                Makes text bigger across the whole app, including passes and buttons. You can switch it off any time.
              </span>
            </span>
            <span className="profile-toggle__state" aria-hidden="true">
              {large ? "On" : "Off"}
            </span>
            <span className={`profile-switch ${large ? "is-on" : ""}`} aria-hidden="true">
              <span className="profile-switch__knob" />
            </span>
          </button>

          <div className="profile-row__sep" aria-hidden="true" />

          <div className="profile-row profile-row--static">
            <span className="profile-row__icon profile-row__icon--amber" aria-hidden="true">
              <Languages size={19} />
            </span>
            <span className="grow profile-row__text">
              <span className="profile-row__title">
                Language <span className="profile-soon">English now</span>
              </span>
              <span className="profile-row__desc">
                More language options — isiZulu, Sesotho and Afrikaans — are coming soon. English for now.
              </span>
            </span>
          </div>
        </div>
      </section>

      {/* ---------- Help & info links ---------- */}
      <section className="profile-section" aria-labelledby="profile-help-title">
        <h2 className="section-title" id="profile-help-title">
          Help &amp; info
        </h2>
        <div className="profile-card">
          <Link to="/guide" className="profile-row profile-row--link">
            <span className="profile-row__icon profile-row__icon--amber" aria-hidden="true">
              <BookOpen size={19} />
            </span>
            <span className="grow profile-row__text">
              <span className="profile-row__title">How to ride a bus</span>
              <span className="profile-row__desc">
                Step-by-step for first-timers: finding your stop, paying, and knowing when to get off.
              </span>
            </span>
            <ChevronRight size={18} aria-hidden="true" className="profile-row__chev" />
          </Link>

          <div className="profile-row__sep" aria-hidden="true" />

          <Link to="/alerts" className="profile-row profile-row--link">
            <span className="profile-row__icon profile-row__icon--blue" aria-hidden="true">
              <BellRing size={19} />
            </span>
            <span className="grow profile-row__text">
              <span className="profile-row__title">Service alerts</span>
              <span className="profile-row__desc">
                Delays, diversions and disruptions reported by operators and drivers.
              </span>
            </span>
            <ChevronRight size={18} aria-hidden="true" className="profile-row__chev" />
          </Link>
        </div>
      </section>

      {/* ---------- Driver / operator / platform owner ---------- */}
      <section className="profile-section" aria-labelledby="profile-staff-title">
        <div className="section-head">
          <h2 className="section-title" id="profile-staff-title">
            Are you a driver or bus operator?
          </h2>
        </div>
        <div className="profile-staff">
          <Link to="/driver" className="profile-staff__card">
            <span className="profile-staff__icon" aria-hidden="true">
              <BusFront size={21} />
            </span>
            <span className="profile-staff__title">Driver sign-in</span>
            <span className="profile-staff__desc">
              Sign in with your 6-digit driver code to see your trips, who's boarding and report incidents.
            </span>
            <span className="profile-staff__cta">
              Sign in <ArrowRight size={14} aria-hidden="true" />
            </span>
          </Link>
          <Link to="/operator" className="profile-staff__card">
            <span className="profile-staff__icon profile-staff__icon--amber" aria-hidden="true">
              <LayoutDashboard size={21} />
            </span>
            <span className="profile-staff__title">Operator sign-in</span>
            <span className="profile-staff__desc">
              Sign in with your company access code for your dashboard, fleet, drivers, reports and alerts.
            </span>
            <span className="profile-staff__cta">
              Sign in <ArrowRight size={14} aria-hidden="true" />
            </span>
          </Link>
        </div>
        <Link to="/admin" className="profile-owner">
          <span className="profile-owner__icon" aria-hidden="true">
            <ShieldCheck size={17} />
          </span>
          <span className="grow">
            <span className="profile-owner__title">Platform owner</span>
            <span className="profile-owner__desc">
              Onboard operators, manage sponsored ads, regions and rider reports.
            </span>
          </span>
          <ChevronRight size={17} aria-hidden="true" className="profile-row__chev" />
        </Link>
        <p className="profile-staff__note">
          <Info size={13} aria-hidden="true" /> Driver, operator and platform-owner consoles need a sign-in code in
          v0.2. Demo codes are listed in the README.
        </p>
      </section>

      {/* ---------- About this demo ---------- */}
      <section className="profile-section" aria-labelledby="profile-about-title">
        <h2 className="section-title" id="profile-about-title">
          About this demo
        </h2>
        <div className="profile-card profile-about">
          <ul className="profile-about__list">
            <li>
              <span className="profile-about__dot" aria-hidden="true" />
              <span>
                <strong>Live in Limpopo.</strong> TransitHub is live in Limpopo first — Polokwane and surrounding
                routes — with Gauteng, Western Cape and the rest of South Africa next on the roadmap.
              </span>
            </li>
            <li>
              <span className="profile-about__dot" aria-hidden="true" />
              <span>
                <strong>Fictional operators &amp; demo data.</strong> Polokwane Metro and Limpopo Coaches, plus their
                routes, drivers, ratings and bios, are made up for this pilot.
              </span>
            </li>
            <li>
              <span className="profile-about__dot" aria-hidden="true" />
              <span>
                <strong>Buses are simulated.</strong> Positions, ETAs and crowding are demo estimates — not real GPS,
                sensors or automatic passenger counting.
              </span>
            </li>
            <li>
              <span className="profile-about__dot" aria-hidden="true" />
              <span>
                <strong>No real money.</strong> Credits are demo tokens (1 credit = R1 for easy maths). No payments are
                taken, held or refunded.
              </span>
            </li>
            <li>
              <span className="profile-about__dot" aria-hidden="true" />
              <span>
                <strong>Device-only wallet.</strong> No login and no account — your wallet, passes and history live in
                this browser on this device.
              </span>
            </li>
            <li>
              <span className="profile-about__dot" aria-hidden="true" />
              <span>
                <strong>Reports &amp; sponsors.</strong> Rider reports go to the operator and the TransitHub team;
                your name and number are never shared. Sponsored cards are demo sponsors.
              </span>
            </li>
            <li>
              <span className="profile-about__dot" aria-hidden="true" />
              <span>
                <strong>What's next.</strong> Long-distance seat reservations, real payments, more provinces and more
                languages are planned for later phases.
              </span>
            </li>
          </ul>
        </div>

        <div className="profile-reset">
          <Button
            variant="secondary"
            onClick={openReset}
            icon={<RotateCcw size={16} aria-hidden="true" />}
            className="profile-reset__btn"
          >
            Reset this device
          </Button>
          <p className="help profile-reset__help">
            Clears this device's demo wallet, pass history and saved preferences so you can start fresh.
          </p>
        </div>
      </section>

      {/* ---------- Footer ---------- */}
      <footer className="profile-foot">
        <Logo size={30} to="/" />
        <div className="profile-foot__meta">
          <div className="profile-foot__version">TransitHub · Limpopo pilot v0.2</div>
          <div className="profile-foot__tag">Buses, made easy. · Fictional data, simulated buses, no real payments.</div>
          <div className="profile-foot__since">Started April 2024 · Rebuilt for Limpopo, 2026</div>
        </div>
      </footer>

      {/* ---------- Reset confirmation sheet ---------- */}
      <Sheet
        open={resetOpen}
        onClose={closeReset}
        title="Reset this device?"
        footer={
          <>
            <Button variant="secondary" onClick={closeReset} disabled={resetting}>
              Keep my wallet
            </Button>
            <Button
              variant="danger"
              onClick={confirmReset}
              loading={resetting}
              icon={!resetting ? <RotateCcw size={16} aria-hidden="true" /> : undefined}
            >
              {resetting ? "Resetting…" : "Reset device"}
            </Button>
          </>
        }
      >
        <div className="profile-reset-sheet">
          <div className="profile-reset-sheet__icon" aria-hidden="true">
            <RotateCcw size={22} />
          </div>
          <p className="profile-reset-sheet__lead">
            This clears your demo wallet, pass history and saved preferences from this browser.
          </p>
          <div className="profile-reset-sheet__box">
            <div>
              <span>Wallet &amp; credits</span>
              <strong>Cleared</strong>
            </div>
            <div>
              <span>Passes &amp; boarding codes</span>
              <strong>Cleared</strong>
            </div>
            <div>
              <span>Larger text setting</span>
              <strong>Reset</strong>
            </div>
          </div>
          <p className="help profile-reset-sheet__help">
            You'll start fresh with a new device wallet and 120 welcome demo credits. This can't be undone — existing
            passes and codes stop working on this device.
          </p>
        </div>
      </Sheet>
    </div>
  );
}
