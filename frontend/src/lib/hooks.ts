import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { LiveResponse } from "./types";

export interface PollingState<T> {
  data: T | null;
  error: Error | null;
  loading: boolean;
  lastUpdated: number | null;
  refresh: () => Promise<T | undefined>;
}

/**
 * Poll a fetcher while the tab is visible. Keeps the previous data while
 * refreshing so live screens never flash empty between ticks.
 */
export function usePolling<T>(fetcher: () => Promise<T>, intervalMs = 2000, enabled = true): PollingState<T> {
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const requestId = useRef(0);
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState<number | null>(null);

  const refresh = useCallback(async (): Promise<T | undefined> => {
    const id = ++requestId.current;
    try {
      const result = await fetcherRef.current();
      if (id === requestId.current) {
        setData(result);
        setError(null);
        setLoading(false);
        setLastUpdated(Date.now());
      }
      return result;
    } catch (e) {
      if (id === requestId.current) {
        setError(e instanceof Error ? e : new Error(String(e)));
        setLoading(false);
      }
      return undefined;
    }
  }, []);

  useEffect(() => {
    if (!enabled) {
      setLoading(false);
      return;
    }
    let disposed = false;
    const tick = () => {
      if (!disposed && document.visibilityState !== "hidden") void refresh();
    };
    void refresh();
    const timer = window.setInterval(tick, intervalMs);
    const onVisible = () => {
      if (document.visibilityState === "visible") void refresh();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      disposed = true;
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [enabled, intervalMs, refresh]);

  return { data, error, loading, lastUpdated, refresh };
}

/** Live buses + active alerts, refreshed every 2s (paused while tab hidden). */
export function useLive(intervalMs = 2000) {
  const poll = usePolling<LiveResponse>(() => api.getLive(), intervalMs);
  return {
    live: poll.data,
    loading: poll.loading,
    error: poll.error,
    refresh: poll.refresh,
    lastUpdated: poll.lastUpdated,
  };
}

export function useDocumentTitle(title: string): void {
  useEffect(() => {
    document.title = title ? `${title} · TransitHub` : "TransitHub · Buses, made easy";
  }, [title]);
}

/** Re-render every `intervalMs` so relative timestamps stay fresh. */
export function useNow(intervalMs = 30000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), intervalMs);
    return () => window.clearInterval(timer);
  }, [intervalMs]);
  return now;
}
