import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { api } from "./api";
import type { WalletResponse } from "./types";

interface WalletContextValue {
  wallet: WalletResponse | null;
  loading: boolean;
  error: Error | null;
  refresh: () => Promise<WalletResponse | null>;
  setWallet: (wallet: WalletResponse | null) => void;
}

const WalletContext = createContext<WalletContextValue | null>(null);

/**
 * Anonymous, device-bound wallet. No login: the first call creates the wallet
 * with welcome credits; all state comes from the backend.
 */
export function WalletProvider({ children }: { children: ReactNode }) {
  const [wallet, setWallet] = useState<WalletResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const seq = useRef(0);

  const refresh = useCallback(async (): Promise<WalletResponse | null> => {
    const id = ++seq.current;
    try {
      const w = await api.getWallet();
      if (id === seq.current) {
        setWallet(w);
        setError(null);
        setLoading(false);
      }
      return w;
    } catch (e) {
      if (id === seq.current) {
        setError(e instanceof Error ? e : new Error(String(e)));
        setLoading(false);
      }
      return null;
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const value = useMemo<WalletContextValue>(
    () => ({ wallet, loading, error, refresh, setWallet }),
    [wallet, loading, error, refresh]
  );

  return <WalletContext.Provider value={value}>{children}</WalletContext.Provider>;
}

export function useWallet(): WalletContextValue {
  const ctx = useContext(WalletContext);
  if (!ctx) throw new Error("useWallet must be used inside <WalletProvider>");
  return ctx;
}
