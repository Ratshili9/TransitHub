import { useCallback, useEffect, useState } from "react";

const KEY = "th_text_size";
export type TextSize = "normal" | "large";

export function getTextSize(): TextSize {
  try {
    return window.localStorage.getItem(KEY) === "large" ? "large" : "normal";
  } catch {
    return "normal";
  }
}

export function applyTextSize(size: TextSize): void {
  try {
    if (size === "large") document.documentElement.dataset.textSize = "large";
    else delete document.documentElement.dataset.textSize;
    window.localStorage.setItem(KEY, size);
  } catch {
    /* ignore */
  }
}

/** Accessibility preference: larger rem-based text across the whole app. */
export function useLargeText() {
  const [large, setLargeState] = useState<boolean>(() => getTextSize() === "large");

  useEffect(() => {
    applyTextSize(large ? "large" : "normal");
  }, [large]);

  const setLarge = useCallback((value: boolean) => setLargeState(value), []);
  const toggle = useCallback(() => setLargeState((v) => !v), []);
  return { large, setLarge, toggle };
}
