/**
 * Staff auth tokens (v0.2). Passengers still have no login — their wallet is
 * bound to the anonymous device id. Staff roles: admin (owner), operator, driver.
 * Tokens are opaque bearer tokens issued by the backend and kept in localStorage.
 */
export type Role = "admin" | "operator" | "driver";

const KEYS: Record<Role, string> = {
  admin: "th_admin_token",
  operator: "th_operator_token",
  driver: "th_driver_token",
};

export const auth = {
  getToken(role: Role): string | null {
    try {
      return window.localStorage.getItem(KEYS[role]);
    } catch {
      return null;
    }
  },
  setToken(role: Role, token: string): void {
    try {
      window.localStorage.setItem(KEYS[role], token);
    } catch {
      /* ignore */
    }
  },
  clearToken(role: Role): void {
    try {
      window.localStorage.removeItem(KEYS[role]);
    } catch {
      /* ignore */
    }
  },
  clearAll(): void {
    (Object.keys(KEYS) as Role[]).forEach((r) => auth.clearToken(r));
  },
};

/** Which stored bearer token belongs to an API path (null = public endpoint). */
export function roleForPath(path: string): Role | null {
  if (path.startsWith("/admin") && path !== "/admin/login") return "admin";
  if (path.startsWith("/operator") && path !== "/operator/login") return "operator";
  if (path.startsWith("/driver") && path !== "/driver/login") return "driver";
  return null;
}

/** True when an API error means the staff session is missing/expired/blocked. Accepts ApiError or plain Error. */
export function isAuthError(err: unknown): boolean {
  if (!err || typeof err !== "object") return false;
  const e = err as { status?: number; code?: string };
  return (
    e.status === 401 ||
    e.code === "AUTH_REQUIRED" ||
    e.code === "INVALID_TOKEN" ||
    e.code === "OPERATOR_SUSPENDED" ||
    e.code === "DRIVER_INACTIVE" ||
    e.code === "FORBIDDEN"
  );
}
