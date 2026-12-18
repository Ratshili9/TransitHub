import { createContext, useContext } from "react";
import type { DriverPublic, Operator } from "../../lib/types";

export interface DriverSessionValue {
  driver: DriverPublic;
  operator: Operator;
  /** Sign out: revoke on the server and clear the local token. */
  signOut: () => Promise<void>;
  /** Token/session is no longer valid (expired / suspended / deactivated): back to login. */
  authLost: (message?: string) => void;
}

export const DriverSessionContext = createContext<DriverSessionValue | null>(null);

export function useDriverSession(): DriverSessionValue {
  const ctx = useContext(DriverSessionContext);
  if (!ctx) throw new Error("useDriverSession must be used inside the driver layout");
  return ctx;
}

/** Demo-only driver codes shown in the collapsible hint on the sign-in screen. */
export const DRIVER_DEMO_HINTS: { code: string; name: string; bus: string; route: string }[] = [
  { code: "412806", name: "Tebogo Mokoena", bus: "Bus 101", route: "LP1" },
  { code: "430917", name: "Masingita Mabasa", bus: "Bus 108", route: "LP1" },
  { code: "508221", name: "Thoriso Baloyi", bus: "Bus 205", route: "LP2" },
  { code: "620451", name: "Kgaugelo Mphahlele", bus: "Coach 501", route: "LC1" },
];

export function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] || name;
}
