import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Bus, KeyRound, ShieldCheck } from "lucide-react";
import { Logo } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import type { DriverPublic, Operator } from "../../lib/types";
import { DRIVER_DEMO_HINTS } from "./driverSession";

/**
 * Driver sign-in (v0.2): 6-digit code from the operator.
 * No username/password — code is rotatable by the operator from their Drivers view.
 */
export default function DriverLogin({
  notice,
  onLoggedIn,
}: {
  notice: string | null;
  onLoggedIn: (token: string, driver: DriverPublic, operator: Operator) => void;
}) {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    document.title = "Driver sign-in · TransitHub";
    const t = window.setTimeout(() => inputRef.current?.focus(), 120);
    return () => window.clearTimeout(t);
  }, []);

  const clean = code.replace(/\D/g, "").slice(0, 6);

  async function submit(e?: FormEvent) {
    e?.preventDefault();
    if (busy) return;
    if (clean.length !== 6) {
      setError("Enter the 6-digit code your operator gave you.");
      inputRef.current?.focus();
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await api.driverLogin(clean);
      onLoggedIn(res.token, res.driver, res.operator);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === "INVALID_DRIVER_CODE") setError("That code doesn't match a driver on TransitHub. Check the digits and try again.");
        else if (err.code === "DRIVER_INACTIVE") setError("This driver account is inactive. Ask your operator to reactivate you.");
        else if (err.code === "OPERATOR_SUSPENDED") setError("Your operator is suspended on TransitHub right now. Contact your operator or TransitHub.");
        else if (err.code === "NETWORK") setError("Can't reach TransitHub right now. Check your connection and try again.");
        else setError(err.message || "We couldn't sign you in. Please try again.");
      } else {
        setError("We couldn't sign you in. Please try again.");
      }
      setCode("");
      inputRef.current?.focus();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="driver-login">
      <div className="driver-login__card">
        <div className="driver-login__brand">
          <Logo size={34} light to="/" />
          <span className="driver-topbar__chip">
            <Bus size={12} aria-hidden="true" /> Driver
          </span>
        </div>

        <div className="driver-login__icon" aria-hidden="true">
          <KeyRound size={24} />
        </div>
        <h1 className="driver-login__title">Driver sign-in</h1>
        <p className="driver-login__lead">
          Enter the 6-digit code your operator gave you to open your trip console.
        </p>

        {notice && (
          <div className="driver-login__notice" role="status">
            {notice}
          </div>
        )}

        <form className="driver-login__form" onSubmit={submit} noValidate>
          <label className="driver-login__label" htmlFor="driver-code">
            Driver code
          </label>
          <input
            ref={inputRef}
            id="driver-code"
            name="driver-code"
            className="driver-login__input"
            type="text"
            inputMode="numeric"
            pattern="[0-9]*"
            autoComplete="off"
            autoCapitalize="off"
            spellCheck={false}
            maxLength={6}
            placeholder="••••••"
            value={code}
            onChange={(e) => {
              setCode(e.target.value.replace(/\D/g, "").slice(0, 6));
              if (error) setError(null);
            }}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? "driver-code-error" : "driver-code-help"}
            disabled={busy}
          />
          <p className="driver-login__help" id="driver-code-help">
            Your operator can see and rotate this code in their dashboard → Drivers.
          </p>

          {error && (
            <div className="driver-login__error" id="driver-code-error" role="alert">
              {error}
            </div>
          )}

          <button type="submit" className="driver-login__submit" disabled={busy || clean.length !== 6}>
            {busy ? <span className="btn__spin" aria-hidden="true" /> : null}
            {busy ? "Signing in…" : "Sign in"}
            {!busy && <ArrowRight size={17} aria-hidden="true" />}
          </button>
        </form>

        <details className="driver-login__demo">
          <summary>Pilot demo codes</summary>
          <p>
            Demo data only — real driver codes are private and can be rotated by the operator.
          </p>
          <ul>
            {DRIVER_DEMO_HINTS.map((d) => (
              <li key={d.code}>
                <button type="button" onClick={() => setCode(d.code)} disabled={busy}>
                  <span className="mono driver-login__democode">{d.code}</span>
                  <span>
                    {d.name} · {d.bus} · {d.route}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <p className="driver-login__demo-foot">All 8 codes are listed in the README.</p>
        </details>

        <div className="driver-login__links">
          <Link to="/">← Passenger app</Link>
          <Link to="/operator">Operator sign-in</Link>
          <Link to="/admin">Platform owner</Link>
        </div>
        <p className="driver-login__fine">
          <ShieldCheck size={13} aria-hidden="true" /> Drivers only see trips assigned to them. Sign-in codes are
          pilot-grade — never share yours.
        </p>
      </div>
    </div>
  );
}
