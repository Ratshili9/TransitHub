import { getDeviceId } from "./device";
import type {
  CreatePassRequest,
  CreatePassResponse,
  DriverIncidentRequest,
  DriverManifest,
  DriverTrip,
  LiveResponse,
  OperatorAlertRequest,
  OperatorOverview,
  Operator,
  Pass,
  PassDetailResponse,
  Quote,
  QuoteRequest,
  RouteDetail,
  RouteKind,
  RouteSummary,
  ServiceAlert,
  WalletResponse,
} from "./types";

/** Error thrown for any non-2xx response or network failure. */
export class ApiError extends Error {
  status: number;
  code: string;
  constructor(message: string, code = "UNKNOWN", status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

type Query = Record<string, string | number | boolean | null | undefined>;

function qs(params?: Query): string {
  if (!params) return "";
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  // Send the anonymous device id on every call; read endpoints ignore it.
  try {
    headers.set("X-Device-Id", getDeviceId());
  } catch {
    /* ignore */
  }
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { ...init, headers });
  } catch {
    throw new ApiError("Can't reach TransitHub right now. Check your connection and try again.", "NETWORK", 0);
  }
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }
  if (!res.ok) {
    const err = (data as { error?: { code?: string; message?: string } } | null)?.error;
    throw new ApiError(err?.message || `Something went wrong (${res.status}).`, err?.code || "HTTP_ERROR", res.status);
  }
  return data as T;
}

function post<T>(path: string, body?: unknown, extraHeaders?: Record<string, string>): Promise<T> {
  return request<T>(path, {
    method: "POST",
    body: body === undefined ? undefined : JSON.stringify(body),
    headers: extraHeaders,
  });
}

function makeIdempotencyKey(): string {
  try {
    return crypto.randomUUID();
  } catch {
    return `idem-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  }
}

export const api = {
  // ---- public read ----
  getOperators: () => request<{ operators: Operator[] }>("/operators"),
  getRoutes: (params?: { kind?: RouteKind | "all"; operator_id?: string }) => {
    const query = params
      ? {
          kind: params.kind && params.kind !== "all" ? params.kind : undefined,
          operator_id: params.operator_id || undefined,
        }
      : undefined;
    return request<{ routes: RouteSummary[] }>(`/routes${qs(query)}`);
  },
  getRoute: (id: string) => request<RouteDetail>(`/routes/${encodeURIComponent(id)}`),
  getLive: () => request<LiveResponse>("/live"),
  getAlerts: (params?: { operator_id?: string; route_id?: string }) =>
    request<{ alerts: ServiceAlert[] }>(`/alerts${qs(params)}`),

  // ---- wallet ----
  getWallet: () => request<WalletResponse>("/wallet"),
  updateWalletName: (display_name: string) => request<{ id: string; display_name: string }>("/wallet", {
    method: "PATCH",
    body: JSON.stringify({ display_name }),
  }),
  topup: (amount_credits: number) => post<{ wallet: WalletResponse }>("/wallet/topup", { amount_credits }),
  setPin: (pin: string, current_pin?: string) =>
    post<{ pin_set: boolean }>("/wallet/pin", current_pin ? { pin, current_pin } : { pin }),

  // ---- passes ----
  quote: (body: QuoteRequest) => post<Quote>("/passes/quote", body),
  createPass: (body: CreatePassRequest, idempotencyKey?: string) =>
    post<CreatePassResponse>("/passes", body, { "Idempotency-Key": idempotencyKey || makeIdempotencyKey() }),
  cancelPass: (passId: string) => post<{ pass: Pass; wallet: WalletResponse }>(`/passes/${encodeURIComponent(passId)}/cancel`),
  getPass: (passId: string) => request<PassDetailResponse>(`/passes/${encodeURIComponent(passId)}`),

  // ---- driver ----
  getDriverTrips: () => request<{ trips: DriverTrip[] }>("/driver/trips"),
  getManifest: (tripId: string) => request<DriverManifest>(`/driver/trips/${encodeURIComponent(tripId)}/manifest`),
  startTrip: (tripId: string) => post<{ trip: DriverTrip }>(`/driver/trips/${encodeURIComponent(tripId)}/start`),
  endTrip: (tripId: string) => post<{ trip: DriverTrip }>(`/driver/trips/${encodeURIComponent(tripId)}/end`),
  resumeTrip: (tripId: string) => post<{ trip: DriverTrip }>(`/driver/trips/${encodeURIComponent(tripId)}/resume`),
  boardPass: (tripId: string, passId: string) =>
    post<{ pass: Pass; manifest: DriverManifest }>(
      `/driver/trips/${encodeURIComponent(tripId)}/passes/${encodeURIComponent(passId)}/board`
    ),
  alightPass: (tripId: string, passId: string) =>
    post<{ pass: Pass; manifest: DriverManifest }>(
      `/driver/trips/${encodeURIComponent(tripId)}/passes/${encodeURIComponent(passId)}/alight`
    ),
  recordWalkup: (tripId: string, type: "board" | "alight", count = 1) =>
    post<{ walkups: { boardings: number; alightings: number }; summary: DriverManifest["summary"]; trip: DriverTrip }>(
      `/driver/trips/${encodeURIComponent(tripId)}/walkups`,
      { type, count }
    ),
  setCrowding: (tripId: string, crowding: "seats" | "standing" | "full") =>
    post<{ trip: DriverTrip; summary: DriverManifest["summary"] }>(
      `/driver/trips/${encodeURIComponent(tripId)}/crowding`,
      { crowding }
    ),
  reportIncident: (tripId: string, body: DriverIncidentRequest) =>
    post<{ alert: ServiceAlert; trip: DriverTrip }>(`/driver/trips/${encodeURIComponent(tripId)}/incidents`, body),

  // ---- operator ----
  getOperatorOverview: (operatorId: string) =>
    request<OperatorOverview>(`/operator/overview${qs({ operator_id: operatorId })}`),
  createOperatorAlert: (body: OperatorAlertRequest) => post<{ alert: ServiceAlert }>("/operator/alerts", body),
  resolveAlert: (alertId: string) => post<{ alert: ServiceAlert }>(`/operator/alerts/${encodeURIComponent(alertId)}/resolve`),
};

export type Api = typeof api;
