import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, Outlet } from "react-router-dom";
import { ArrowUpRight, Bus, LogOut } from "lucide-react";
import { Logo } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import { auth, isAuthError } from "../../lib/auth";
import type { DriverPublic, Operator } from "../../lib/types";
import DriverLogin from "./DriverLogin";
import { DriverSessionContext, type DriverSessionValue } from "./driverSession";
import "../../styles/driver.css";

type AuthState =
  | { status: "checking" }
  | { status: "out" }
  | { status: "in"; driver: DriverPublic; operator: Operator };

/**
 * Dark, one-thumb driver shell. v0.2: requires a driver sign-in (6-digit code);
 * drivers only see the trips assigned to them. No bottom tabs — focused tool.
 */
export default function DriverLayout() {
  const [state, setState] = useState<AuthState>({ status: "checking" });
  const [notice, setNotice] = useState<string | null>(null);
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    let alive = true;
    const token = auth.getToken("driver");
    if (!token) {
      setState({ status: "out" });
      return;
    }
    api
      .driverSession()
      .then((res) => {
        if (alive) setState({ status: "in", driver: res.driver, operator: res.operator });
      })
      .catch((err) => {
        if (!alive) return;
        auth.clearToken("driver");
        setState({ status: "out" });
        if (err instanceof ApiError && err.code === "OPERATOR_SUSPENDED") {
          setNotice("Your operator is suspended on TransitHub right now. Contact your operator or TransitHub.");
        }
      });
    return () => {
      alive = false;
    };
  }, []);

  const handleLoggedIn = useCallback((token: string, driver: DriverPublic, operator: Operator) => {
    auth.setToken("driver", token);
    setNotice(null);
    setState({ status: "in", driver, operator });
  }, []);

  const signOut = useCallback(async () => {
    setSigningOut(true);
    try {
      await api.logout("driver");
    } finally {
      setSigningOut(false);
      setNotice(null);
      setState({ status: "out" });
    }
  }, []);

  const authLost = useCallback((message?: string) => {
    auth.clearToken("driver");
    setNotice(message ?? "Your session ended. Please sign in again.");
    setState({ status: "out" });
  }, []);

  const session = useMemo<DriverSessionValue | null>(
    () =>
      state.status === "in"
        ? { driver: state.driver, operator: state.operator, signOut, authLost }
        : null,
    [state, signOut, authLost]
  );

  useEffect(() => {
    if (state.status === "out") document.title = "Driver sign-in · TransitHub";
  }, [state.status]);

  return (
    <div className="driver-viewport">
      <div className="driver-root">
        <header className="driver-topbar">
          <div className="row" style={{ gap: 10 }}>
            <Logo size={30} light to="/" />
            <span className="driver-topbar__chip">
              <Bus size={12} aria-hidden="true" /> Driver
            </span>
          </div>
          <div className="driver-topbar__actions">
            {state.status === "in" && (
              <span className="driver-topbar__who" title={`${state.driver.name} · ${state.operator.name}`}>
                {state.driver.name} <span aria-hidden="true">·</span> {state.operator.short_name || state.operator.name}
              </span>
            )}
            <Link
              to="/"
              className="row text-xs strong driver-topbar__link"
              style={{ color: "var(--ink-2)", gap: 4, textDecoration: "none", minHeight: 44, padding: "0 2px" }}
              aria-label="Open the passenger app"
            >
              Passenger app <ArrowUpRight size={14} aria-hidden="true" />
            </Link>
            {state.status === "in" && (
              <button
                type="button"
                className="driver-topbar__signout"
                onClick={() => void signOut()}
                disabled={signingOut}
                aria-label="Sign out of the driver console"
              >
                <LogOut size={15} aria-hidden="true" />
                <span>Sign out</span>
              </button>
            )}
          </div>
        </header>
        <main>
          {state.status === "checking" && (
            <div className="driver-authcheck" role="status" aria-live="polite">
              <span className="spinner" aria-hidden="true" />
              <span>Checking your driver session…</span>
            </div>
          )}
          {state.status === "out" && <DriverLogin notice={notice} onLoggedIn={handleLoggedIn} />}
          {state.status === "in" && session && (
            <DriverSessionContext.Provider value={session}>
              <Outlet />
            </DriverSessionContext.Provider>
          )}
        </main>
      </div>
    </div>
  );
}
