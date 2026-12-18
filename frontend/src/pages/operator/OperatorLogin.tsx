import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, BusFront, ClipboardList, Info, LogIn, ShieldCheck, Sparkles } from "lucide-react";
import { Button, Logo } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { auth } from "../../lib/auth";
import type { Operator } from "../../lib/types";

const DEMO_CODES: { name: string; code: string }[] = [
  { name: "Polokwane Metro", code: "PM-7K4Q2X" },
  { name: "Limpopo Coaches", code: "LC-9T2M8V" },
];

function loginErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.code) {
      case "INVALID_OPERATOR_CODE":
        return "That code doesn't match an operator on TransitHub. Check the code and try again.";
      case "OPERATOR_SUSPENDED":
        return "This operator is suspended. Contact TransitHub to reactivate your company.";
      case "NETWORK":
        return "Can't reach TransitHub right now. Check your connection and try again.";
      case "VALIDATION":
        return error.message || "Enter your company access code to continue.";
      default:
        return error.message || "We couldn't sign you in. Please try again.";
    }
  }
  return "We couldn't sign you in. Please try again.";
}

/**
 * Company access-code sign-in for the operator dashboard. No operator switcher:
 * the token returned here scopes every /api/operator call to this company.
 */
export default function OperatorLogin({
  notice,
  onSignedIn,
}: {
  /** Contextual message after sign-out / session expiry / suspension. */
  notice?: string | null;
  onSignedIn: (operator: Operator) => void;
}) {
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function pickCode(value: string) {
    setCode(value);
    setError(null);
    inputRef.current?.focus();
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    const value = code.trim().toUpperCase();
    if (!value) {
      setError("Enter your company access code to continue.");
      inputRef.current?.focus();
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const response = await api.operatorLogin(value);
      auth.setToken("operator", response.token);
      onSignedIn(response.operator);
    } catch (caught) {
      setError(loginErrorMessage(caught));
      inputRef.current?.focus();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="operator-viewport op-login-root">
      <main className="op-login">
        <div className="op-login__top">
          <Logo size={40} to={null} />
          <span className="op-login__pill">Operator console</span>
        </div>

        <section className="op-login__card" aria-labelledby="op-login-title">
          <span className="op-login__mark" aria-hidden="true">
            <ShieldCheck size={22} />
          </span>
          <h1 className="op-login__title" id="op-login-title">
            Operator sign-in
          </h1>
          <p className="op-login__sub">
            Enter your company access code to open your dashboard — fleet, routes, drivers, rider reports and alerts.
          </p>

          {notice && (
            <div className="op-login__notice" role="status">
              <Info size={15} aria-hidden="true" />
              <span>{notice}</span>
            </div>
          )}

          <form className="op-login__form" onSubmit={handleSubmit} noValidate>
            <div className="op-field">
              <label className="label" htmlFor="op-login-code">
                Company access code
              </label>
              <input
                id="op-login-code"
                ref={inputRef}
                className="input op-login__input mono"
                type="text"
                value={code}
                onChange={(event) => {
                  setCode(event.target.value.toUpperCase());
                  if (error) setError(null);
                }}
                placeholder="e.g. PM-7K4Q2X"
                autoComplete="off"
                autoCapitalize="characters"
                autoCorrect="off"
                spellCheck={false}
                maxLength={24}
                autoFocus
                disabled={submitting}
                aria-required="true"
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? "op-login-error op-login-hint" : "op-login-hint"}
              />
              <p className="op-field__hint" id="op-login-hint">
                Your company access code is shared by your operator. It is not a personal login.
              </p>
              {error && (
                <p className="op-field__error" id="op-login-error" role="alert">
                  <AlertCircle size={14} aria-hidden="true" /> {error}
                </p>
              )}
            </div>
            <Button type="submit" size="lg" full loading={submitting} icon={<LogIn size={17} aria-hidden="true" />}>
              {submitting ? "Signing in…" : "Sign in"}
            </Button>
          </form>

          <details className="op-login__demo">
            <summary>
              <Sparkles size={14} aria-hidden="true" /> Pilot demo codes
            </summary>
            <div className="op-login__codes">
              {DEMO_CODES.map((item) => (
                <button
                  key={item.code}
                  type="button"
                  className="op-login__code"
                  onClick={() => pickCode(item.code)}
                  aria-label={`Use demo code for ${item.name}: ${item.code}`}
                >
                  <span className="op-login__codename">{item.name}</span>
                  <span className="op-login__codeval mono">{item.code}</span>
                </button>
              ))}
            </div>
            <p className="op-login__demohint">
              Demo codes only — tap one to fill it in. Codes are rotated before any live launch.
            </p>
          </details>
        </section>

        <nav className="op-login__links" aria-label="Other TransitHub entry points">
          <Link to="/" className="op-login__link">
            <BusFront size={15} aria-hidden="true" /> Passenger app
          </Link>
          <span className="op-login__linksep" aria-hidden="true" />
          <Link to="/driver" className="op-login__link">
            <ClipboardList size={15} aria-hidden="true" /> Driver sign-in
          </Link>
          <span className="op-login__linksep" aria-hidden="true" />
          <Link to="/admin" className="op-login__link">
            <ShieldCheck size={15} aria-hidden="true" /> Platform owner
          </Link>
        </nav>

        <p className="op-login__foot">
          Demo data — simulated buses, fictional operators and demo credits. Not real schedules. Pilot v0.2 · Limpopo.
        </p>
      </main>
    </div>
  );
}
