/** Anonymous device identity — the wallet is bound to this browser, no login. */
const DEVICE_KEY = "th_device_id";

export function getDeviceId(): string {
  try {
    let id = window.localStorage.getItem(DEVICE_KEY);
    if (!id) {
      id =
        typeof crypto !== "undefined" && "randomUUID" in crypto
          ? crypto.randomUUID()
          : `dev-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
      window.localStorage.setItem(DEVICE_KEY, id);
    }
    return id;
  } catch {
    // Private mode / storage blocked: fall back to an in-memory id for this tab.
    if (!memId) memId = `mem-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
    return memId;
  }
}

let memId: string | null = null;

export function resetDevice(): void {
  try {
    window.localStorage.removeItem(DEVICE_KEY);
    window.localStorage.removeItem("th_text_size");
  } catch {
    /* ignore */
  }
  memId = null;
}
