import { getDeviceId } from "./device";
import { auth, roleForPath } from "./auth";
import type {
  Ad,
  AdCreateRequest,
  AdUpdateRequest,
  AdminLoginResponse,
  AdminOperatorCreateRequest,
  AdminOperatorSummary,
  AdminOverview,
  CreatePassRequest,
  CreatePassResponse,
  CreateReportRequest,
  DriverAdmin,
  DriverCreateRequest,
  DriverIncidentRequest,
  DriverLoginResponse,
  DriverManifest,
  DriverPublic,
  DriverTrip,
  DriverUpdateRequest,
  LiveResponse,
  Operator,
  OperatorAlertRequest,
  OperatorLoginResponse,
  OperatorOverview,
  OperatorProfile,
  Pass,
  PassDetailResponse,
  Quote,
  QuoteRequest,
  Region,
  RegionStatus,
  Report,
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
  // Anonymous passenger device id (ignored by staff endpoints).
  try {
    headers.set("X-Device-Id", getDeviceId());
  } catch {
    /* ignore */
  }
  // v0.2: attach the bearer token matching the endpoint's role, unless the caller set one.
  if (!headers.has("Authorization")) {
    const role = roleForPath(path);
    const token = role ? auth.getToken(role) : null;
    if (token) headers.set("Authorization", `Bearer ${token}`);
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

function patch<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, { method: "PATCH", body: JSON.stringify(body) });
}

function makeIdempotencyKey(): string {
  try {
    return crypto.randomUUID();
  } catch {
    return `idem-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  }
}

export const api = {
  /* ---------------- public read ---------------- */
  getOperators: () => request<{ operators: Operator[] }>("/operators"),
  getOperatorProfile: (id: string) => request<OperatorProfile>(`/operators/${encodeURIComponent(id)}`),
  getRegions: () => request<{ regions: Region[] }>("/regions"),
  getAds: (placement: "home_banner" = "home_banner") => request<{ ads: Ad[] }>(`/ads${qs({ placement })}`),
  clickAd: (id: string) => post<{ ok: boolean }>(`/ads/${encodeURIComponent(id)}/click`),
  createReport: (body: CreateReportRequest) => post<{ report: Report }>("/reports", body),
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

  /* ---------------- wallet ---------------- */
  getWallet: () => request<WalletResponse>("/wallet"),
  updateWalletName: (display_name: string) =>
    request<{ id: string; display_name: string }>("/wallet", {
      method: "PATCH",
      body: JSON.stringify({ display_name }),
    }),
  topup: (amount_credits: number) => post<{ wallet: WalletResponse }>("/wallet/topup", { amount_credits }),
  setPin: (pin: string, current_pin?: string) =>
    post<{ pin_set: boolean }>("/wallet/pin", current_pin ? { pin, current_pin } : { pin }),

  /* ---------------- passes ---------------- */
  quote: (body: QuoteRequest) => post<Quote>("/passes/quote", body),
  createPass: (body: CreatePassRequest, idempotencyKey?: string) =>
    post<CreatePassResponse>("/passes", body, { "Idempotency-Key": idempotencyKey || makeIdempotencyKey() }),
  cancelPass: (passId: string) =>
    post<{ pass: Pass; wallet: WalletResponse }>(`/passes/${encodeURIComponent(passId)}/cancel`),
  getPass: (passId: string) => request<PassDetailResponse>(`/passes/${encodeURIComponent(passId)}`),

  /* ---------------- auth ---------------- */
  adminLogin: (code: string) => post<AdminLoginResponse>("/admin/login", { code }),
  operatorLogin: (code: string) => post<OperatorLoginResponse>("/operator/login", { code }),
  driverLogin: (code: string) => post<DriverLoginResponse>("/driver/login", { code }),
  adminSession: () => request<{ role: "admin"; expires_at: string }>("/admin/session"),
  operatorSession: () => request<{ role: "operator"; operator: Operator; expires_at: string }>("/operator/session"),
  driverSession: () =>
    request<{ role: "driver"; driver: DriverPublic; operator: Operator; expires_at: string }>("/driver/session"),
  logout: async (role: "admin" | "operator" | "driver"): Promise<void> => {
    const token = auth.getToken(role);
    try {
      if (token) {
        await request<{ ok: boolean }>("/auth/logout", {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
        });
      }
    } catch {
      /* best-effort: always clear locally */
    } finally {
      auth.clearToken(role);
    }
  },

  /* ---------------- operator (company token) ---------------- */
  getOperatorOverview: () => request<OperatorOverview>("/operator/overview"),
  createOperatorAlert: (body: OperatorAlertRequest) => post<{ alert: ServiceAlert }>("/operator/alerts", body),
  resolveAlert: (alertId: string) =>
    post<{ alert: ServiceAlert }>(`/operator/alerts/${encodeURIComponent(alertId)}/resolve`),
  getOperatorDrivers: () => request<{ drivers: DriverAdmin[] }>("/operator/drivers"),
  createDriver: (body: DriverCreateRequest) => post<{ driver: DriverAdmin }>("/operator/drivers", body),
  updateDriver: (id: string, body: DriverUpdateRequest) =>
    patch<{ driver: DriverAdmin }>(`/operator/drivers/${encodeURIComponent(id)}`, body),
  rotateDriverCode: (id: string) =>
    post<{ driver: DriverAdmin }>(`/operator/drivers/${encodeURIComponent(id)}/rotate-code`),
  assignDriver: (tripId: string, driverId: string | null) =>
    post<{ trip: DriverTrip; driver: DriverAdmin | null }>(
      `/operator/trips/${encodeURIComponent(tripId)}/assign-driver`,
      { driver_id: driverId }
    ),
  getOperatorReports: (status: "open" | "resolved" | "all" = "all") =>
    request<{ reports: Report[] }>(`/operator/reports${qs({ status })}`),
  resolveReport: (id: string, note?: string) =>
    post<{ report: Report }>(`/operator/reports/${encodeURIComponent(id)}/resolve`, { note: note || null }),

  /* ---------------- driver (driver token) ---------------- */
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

  /* ---------------- admin / platform owner ---------------- */
  getAdminOverview: () => request<AdminOverview>("/admin/overview"),
  getAdminOperators: () => request<{ operators: AdminOperatorSummary[] }>("/admin/operators"),
  createAdminOperator: (body: AdminOperatorCreateRequest) =>
    post<{ operator: AdminOperatorSummary }>("/admin/operators", body),
  suspendOperator: (id: string) =>
    post<{ operator: AdminOperatorSummary }>(`/admin/operators/${encodeURIComponent(id)}/suspend`),
  activateOperator: (id: string) =>
    post<{ operator: AdminOperatorSummary }>(`/admin/operators/${encodeURIComponent(id)}/activate`),
  rotateOperatorCode: (id: string) =>
    post<{ operator: AdminOperatorSummary }>(`/admin/operators/${encodeURIComponent(id)}/rotate-code`),
  getAdminAds: () => request<{ ads: Ad[] }>("/admin/ads"),
  createAdminAd: (body: AdCreateRequest) => post<{ ad: Ad }>("/admin/ads", body),
  updateAdminAd: (id: string, body: AdUpdateRequest) =>
    patch<{ ad: Ad }>(`/admin/ads/${encodeURIComponent(id)}`, body),
  deleteAdminAd: (id: string) =>
    request<{ ok: boolean }>(`/admin/ads/${encodeURIComponent(id)}`, { method: "DELETE" }),
  getAdminRegions: () => request<{ regions: Region[] }>("/admin/regions"),
  updateAdminRegion: (id: string, status: RegionStatus) =>
    patch<{ region: Region }>(`/admin/regions/${encodeURIComponent(id)}`, { status }),
  getAdminReports: (status: "open" | "resolved" | "all" = "all") =>
    request<{ reports: Report[] }>(`/admin/reports${qs({ status })}`),
  resolveAdminReport: (id: string, note?: string) =>
    post<{ report: Report }>(`/admin/reports/${encodeURIComponent(id)}/resolve`, { note: note || null }),
};

export type Api = typeof api;
