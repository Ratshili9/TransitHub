import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  Building2,
  CircleAlert,
  Eye,
  EyeOff,
  Flag,
  LockKeyhole,
  Map,
  Megaphone,
  Radio,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Button, Logo } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { auth } from "../../lib/auth";
import { useDocumentTitle } from "../../lib/hooks";

export interface AdminLoginProps {
  /** Shown when a session expired, the owner signed out, etc. */
  notice?: string | null;
  onSignedIn: () => void;
}

/**
 * Platform-owner sign-in. Warm paper background, dark emerald "control room"
 * pitch panel on wide screens and a compact owner sign-in card (max 420px).
 * The owner code is never printed, hinted or logged here.
 */
export default function AdminLogin({ notice, onSignedIn }: AdminLoginProps) {
  useDocumentTitle("Platform owner sign-in");
  const [code, setCode] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const trimmed = code.trim();
    if (!trimmed) {
      setError("Enter your owner access code.");
      inputRef.current?.focus();
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const response = await api.adminLogin(trimmed);
      auth.setToken("admin", response.token);
      onSignedIn();
    } catch (caught) {
      if (
        caught instanceof ApiError &&
        (caught.status === 401 || caught.code === "INVALID_ADMIN_CODE" || caught.code === "AUTH_REQUIRED")
      ) {
        setError("That owner code isn't right.");
      } else if (caught instanceof ApiError && caught.code === "NETWORK") {
        setError("Can't reach TransitHub right now. Check your connection and try again.");
      } else {
        setError(caught instanceof ApiError ? caught.message : "We couldn't sign you in. Please try again.");
      }
      inputRef.current?.focus();
      inputRef.current?.select();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="admin-viewport admin-login">
      <div className="admin-login__glow" aria-hidden="true" />
      <div className="admin-login__wrap">
        <aside className="admin-login__aside" aria-label="About the owner console">
          <div className="admin-login__aside-top">
            <Logo size={38} light to={null} />
            <span className="admin-owner-chip admin-owner-chip--dark">
              <ShieldCheck size={13} aria-hidden="true" /> Platform owner
            </span>
          </div>

          <div className="admin-login__pitch">
            <span className="admin-login__eyebrow">
              <Sparkles size={13} aria-hidden="true" /> Owner console
            </span>
            <h2 className="admin-login__pitch-title">
              Run the network,
              <br />
              end to end.
            </h2>
            <p className="admin-login__pitch-copy">
              Onboard bus companies, watch every trip, manage Sponsored cards, and decide where TransitHub rolls
              out next.
            </p>
            <ul className="admin-login__features">
              <li>
                <span className="admin-login__feature-icon">
                  <Building2 size={15} aria-hidden="true" />
                </span>
                <span>
                  <strong>Onboard operators</strong> with a starter network so they can go live straight away.
                </span>
              </li>
              <li>
                <span className="admin-login__feature-icon">
                  <Megaphone size={15} aria-hidden="true" />
                </span>
                <span>
                  <strong>Run Sponsored cards</strong> on passenger Home — create, pause or remove them any time.
                </span>
              </li>
              <li>
                <span className="admin-login__feature-icon">
                  <Map size={15} aria-hidden="true" />
                </span>
                <span>
                  <strong>Control the rollout</strong> one province at a time, starting with Limpopo.
                </span>
              </li>
              <li>
                <span className="admin-login__feature-icon">
                  <Flag size={15} aria-hidden="true" />
                </span>
                <span>
                  <strong>Resolve rider reports</strong> and keep operators accountable.
                </span>
              </li>
            </ul>
          </div>

          <div className="admin-login__aside-foot">
            <span className="admin-login__aside-pulse">
              <Radio size={13} aria-hidden="true" /> Limpopo first. The rest of South Africa next.
            </span>
            <span>Demo data · Pilot v0.2</span>
          </div>
        </aside>

        <main className="admin-login__main">
          <div className="admin-login__card">
            <div className="admin-login__card-top">
              <Logo size={36} to={null} />
              <span className="admin-owner-chip">
                <ShieldCheck size={13} aria-hidden="true" /> Owner console
              </span>
            </div>

            <h1 className="admin-login__title">Platform owner sign-in</h1>
            <p className="admin-login__sub">
              Enter your owner access code to open the console. This is separate from operator and driver sign-in.
            </p>

            {notice && (
              <div className="notice notice--amber admin-login__notice" role="status">
                <CircleAlert size={16} aria-hidden="true" />
                <div>{notice}</div>
              </div>
            )}

            <form className="admin-login__form" onSubmit={(event) => void handleSubmit(event)} noValidate>
              <div className="field">
                <label className="label" htmlFor="admin-code">
                  Owner access code
                </label>
                <div className="admin-login__inputwrap">
                  <LockKeyhole className="admin-login__inputicon" size={17} aria-hidden="true" />
                  <input
                    id="admin-code"
                    ref={inputRef}
                    className="input admin-login__input"
                    type={show ? "text" : "password"}
                    name="owner-code"
                    value={code}
                    onChange={(event) => {
                      setCode(event.target.value);
                      if (error) setError(null);
                    }}
                    placeholder="Enter your owner code"
                    autoComplete="current-password"
                    autoCapitalize="off"
                    autoCorrect="off"
                    spellCheck={false}
                    autoFocus
                    disabled={busy}
                    aria-invalid={error ? true : undefined}
                    aria-describedby={`admin-code-help${error ? " admin-code-error" : ""}`}
                    required
                  />
                  <button
                    type="button"
                    className="admin-login__reveal"
                    onClick={() => setShow((value) => !value)}
                    aria-label={show ? "Hide owner code" : "Show owner code"}
                    aria-pressed={show}
                    disabled={busy}
                  >
                    {show ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
                  </button>
                </div>
                {error && (
                  <p className="error-text admin-login__error" id="admin-code-error" role="alert">
                    <CircleAlert size={14} aria-hidden="true" /> {error}
                  </p>
                )}
              </div>

              <Button
                type="submit"
                size="lg"
                full
                loading={busy}
                iconRight={!busy ? <ArrowRight size={17} aria-hidden="true" /> : undefined}
              >
                {busy ? "Signing in…" : "Sign in"}
              </Button>
            </form>

            <p className="help admin-login__help" id="admin-code-help">
              The owner code is set with <code>TH_ADMIN_CODE</code> (or generated into{" "}
              <code>backend/data/admin-code.txt</code> in local demos).
            </p>

            <div className="admin-login__links">
              <Link to="/" className="admin-textlink">
                <ArrowLeft size={14} aria-hidden="true" /> Back to passenger app
              </Link>
              <span className="admin-login__links-sep" aria-hidden="true">
                ·
              </span>
              <Link to="/operator" className="admin-textlink">
                Operator sign-in
              </Link>
            </div>
          </div>

          <p className="admin-login__fine">
            Demo data · Pilot v0.2 · Fictional operators, ads and reports. Never share a real owner code.
          </p>
        </main>
      </div>
    </div>
  );
}
