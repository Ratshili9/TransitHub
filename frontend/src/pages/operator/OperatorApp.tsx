import { useCallback, useEffect, useState } from "react";
import "../../styles/operator.css";
import { Logo, Spinner } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { auth, isAuthError } from "../../lib/auth";
import type { Operator } from "../../lib/types";
import OperatorLogin from "./OperatorLogin";
import OperatorWorkspace from "./OperatorWorkspace";

type Phase = "checking" | "login" | "ready";

const SESSION_ENDED = "Your session has ended. Sign in again to continue.";
const SUSPENDED_NOTICE = "This operator is suspended. Contact TransitHub to reactivate your company.";

/**
 * `/operator` v0.2 entry point — a real company login.
 * No stored token → sign-in; stored token → validated with GET /api/operator/session.
 * Any 401/403 from the workspace (expired token, admin suspension) clears the token
 * and returns to the sign-in screen with a contextual notice.
 */
export default function OperatorApp() {
  const [phase, setPhase] = useState<Phase>(() => (auth.getToken("operator") ? "checking" : "login"));
  const [operator, setOperator] = useState<Operator | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (phase !== "ready") document.title = "Operator sign-in · TransitHub";
  }, [phase]);

  useEffect(() => {
    if (phase !== "checking") return;
    let cancelled = false;
    const token = auth.getToken("operator");
    if (!token) {
      setPhase("login");
      return;
    }
    api
      .operatorSession()
      .then((session) => {
        if (cancelled) return;
        setOperator(session.operator);
        setNotice(null);
        setPhase("ready");
      })
      .catch((caught) => {
        if (cancelled) return;
        auth.clearToken("operator");
        if (isAuthError(caught) || caught instanceof ApiError) {
          setNotice(caught instanceof ApiError && caught.code === "OPERATOR_SUSPENDED" ? SUSPENDED_NOTICE : SESSION_ENDED);
        } else {
          setNotice("We couldn't verify your session. Sign in again to continue.");
        }
        setPhase("login");
      });
    return () => {
      cancelled = true;
    };
  }, [phase]);

  const handleSignedIn = useCallback((signedIn: Operator) => {
    setOperator(signedIn);
    setNotice(null);
    setPhase("ready");
  }, []);

  const handleSignOut = useCallback(() => {
    // Clear locally straight away so the sign-in screen is immediate; revoke server-side best-effort.
    void api.logout("operator");
    setOperator(null);
    setNotice("You've been signed out.");
    setPhase("login");
  }, []);

  const handleAuthLost = useCallback((caught?: unknown) => {
    auth.clearToken("operator");
    const suspended = caught instanceof ApiError && caught.code === "OPERATOR_SUSPENDED";
    setOperator(null);
    setNotice(suspended ? SUSPENDED_NOTICE : SESSION_ENDED);
    setPhase("login");
  }, []);

  if (phase === "checking") {
    return (
      <div className="operator-viewport op-login-root">
        <div className="op-login op-login--checking" role="status" aria-live="polite">
          <div className="op-login__top">
            <Logo size={40} to={null} />
          </div>
          <Spinner size={26} />
          <p className="op-login__checkingtext">Checking your session…</p>
        </div>
      </div>
    );
  }

  if (phase === "login" || !operator) {
    return <OperatorLogin notice={notice} onSignedIn={handleSignedIn} />;
  }

  return (
    <OperatorWorkspace
      key={operator.id}
      operator={operator}
      onSignOut={handleSignOut}
      onAuthLost={handleAuthLost}
    />
  );
}
