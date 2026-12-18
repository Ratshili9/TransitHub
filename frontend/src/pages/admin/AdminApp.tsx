import { useCallback, useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import "../../styles/admin.css";
import { ErrorState, Logo, Spinner } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { auth, isAuthError } from "../../lib/auth";
import { useDocumentTitle } from "../../lib/hooks";
import AdminLogin from "./AdminLogin";
import AdminWorkspace from "./AdminWorkspace";

type Phase = "checking" | "login" | "authed";

const SESSION_ENDED = "Your owner session has ended. Sign in again to continue.";

/**
 * `/admin` — Platform owner console. Validates a stored admin token with
 * GET /api/admin/session before showing the workspace. Any admin API 401
 * anywhere in the console drops the token and returns to sign-in with a notice.
 */
export default function AdminApp() {
  const [phase, setPhase] = useState<Phase>(() => (auth.getToken("admin") ? "checking" : "login"));
  const [notice, setNotice] = useState<string | null>(null);
  const [checkError, setCheckError] = useState<string | null>(null);
  const [checkNonce, setCheckNonce] = useState(0);

  useDocumentTitle(phase === "authed" ? "Platform owner" : "Platform owner sign-in");

  useEffect(() => {
    if (phase !== "checking") return;
    let cancelled = false;
    setCheckError(null);
    api
      .adminSession()
      .then(() => {
        if (!cancelled) setPhase("authed");
      })
      .catch((caught: unknown) => {
        if (cancelled) return;
        if (isAuthError(caught as ApiError)) {
          auth.clearToken("admin");
          setNotice(SESSION_ENDED);
          setPhase("login");
        } else {
          setCheckError(caught instanceof Error ? caught.message : "We couldn't check your owner session.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [phase, checkNonce]);

  const handleSignedIn = useCallback(() => {
    setNotice(null);
    setCheckError(null);
    setPhase("authed");
  }, []);

  const handleSessionLost = useCallback((message?: string) => {
    auth.clearToken("admin");
    setNotice(message || SESSION_ENDED);
    setPhase("login");
  }, []);

  const handleSignedOut = useCallback(() => {
    setNotice("You've been signed out. Sign in again whenever you need the console.");
    setPhase("login");
  }, []);

  if (phase === "login") {
    return <AdminLogin notice={notice} onSignedIn={handleSignedIn} />;
  }

  if (phase === "checking") {
    return (
      <div className="admin-viewport admin-splash">
        <div className="admin-splash__card">
          <div className="admin-splash__brand">
            <Logo size={40} to={null} />
            <span className="admin-owner-chip">
              <ShieldCheck size={13} aria-hidden="true" /> Owner console
            </span>
          </div>
          {checkError ? (
            <ErrorState
              title="We couldn't check your owner session"
              message={checkError}
              onRetry={() => {
                setCheckError(null);
                setCheckNonce((value) => value + 1);
              }}
            />
          ) : (
            <div className="admin-splash__loading" role="status" aria-live="polite">
              <Spinner size={24} />
              <span>Checking your owner session…</span>
            </div>
          )}
        </div>
      </div>
    );
  }

  return <AdminWorkspace onSessionLost={handleSessionLost} onSignedOut={handleSignedOut} />;
}
