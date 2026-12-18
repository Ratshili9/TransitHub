import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import type { CSSProperties } from "react";
import {
  ArrowRight,
  Bus,
  BusFront,
  ChevronRight,
  Clock,
  RotateCcw,
  Search,
  SearchX,
  Timer,
  TriangleAlert,
  WifiOff,
  X,
} from "lucide-react";
import {
  BackButton,
  Badge,
  Button,
  CrowdingPill,
  EmptyState,
  ErrorState,
  LiveDot,
  RouteBadge,
  SegmentedControl,
  Skeleton,
} from "../../components/ui";
import { api } from "../../lib/api";
import { formatCredits, formatDuration, formatEta, formatRand } from "../../lib/format";
import { useDocumentTitle, usePolling } from "../../lib/hooks";
import type { RouteKind, RouteSummary } from "../../lib/types";
import "./RoutesPage.css";

type KindFilter = "all" | "local" | "long_distance";

const KIND_OPTIONS: { value: KindFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "local", label: "Local" },
  { value: "long_distance", label: "Long-distance" },
];

interface OperatorOption {
  id: string;
  name: string;
  color: string;
}

function sortByNextDeparture(list: RouteSummary[]): RouteSummary[] {
  return [...list].sort((a, b) => {
    const an = a.next_departure_minutes;
    const bn = b.next_departure_minutes;
    if (an === null && bn === null) return a.code.localeCompare(b.code);
    if (an === null) return 1;
    if (bn === null) return -1;
    if (an !== bn) return an - bn;
    return a.code.localeCompare(b.code);
  });
}

function RoutesSkeleton() {
  return (
    <div className="routes-list" aria-hidden="true">
      {[0, 1, 2].map((i) => (
        <div key={i} className="routes-card routes-card--skeleton">
          <div className="row between">
            <Skeleton width={52} height={26} radius={10} />
            <Skeleton width={92} height={16} />
          </div>
          <Skeleton width="66%" height={20} />
          <Skeleton width="82%" height={14} />
          <Skeleton width="100%" height={66} radius={14} />
          <div className="row between">
            <Skeleton width={104} height={22} radius={99} />
            <Skeleton width={128} height={14} />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function RoutesPage() {
  useDocumentTitle("Find a bus");
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const poll = usePolling<RouteSummary[]>(async () => (await api.getRoutes()).routes, 3000);
  const routes = poll.data;

  const rawKind = params.get("kind");
  const kind: KindFilter = rawKind === "local" || rawKind === "long_distance" ? rawKind : "all";

  const operators = useMemo<OperatorOption[]>(() => {
    const seen = new Map<string, OperatorOption>();
    for (const r of routes ?? []) {
      if (!seen.has(r.operator_id)) {
        seen.set(r.operator_id, { id: r.operator_id, name: r.operator_name, color: r.operator_color || r.color });
      }
    }
    return [...seen.values()];
  }, [routes]);

  const rawOperator = params.get("operator") ?? "all";
  // Unknown operator ids fall back to "all" once routes are known, rather than showing a confusing empty list.
  const operator =
    rawOperator !== "all" && (operators.length === 0 || operators.some((o) => o.id === rawOperator)) ? rawOperator : "all";

  const updateParams = (next: { kind?: KindFilter; operator?: string }) => {
    const p = new URLSearchParams(params);
    const k = next.kind ?? kind;
    const o = next.operator ?? operator;
    if (k === "all") p.delete("kind");
    else p.set("kind", k);
    if (o === "all") p.delete("operator");
    else p.set("operator", o);
    setParams(p, { replace: true });
  };

  const query = search.trim().toLowerCase();
  const tokens = query ? query.split(/\s+/).filter(Boolean) : [];

  const filtered = useMemo(() => {
    const list = (routes ?? []).filter((r) => {
      if (kind !== "all" && r.kind !== kind) return false;
      if (operator !== "all" && r.operator_id !== operator) return false;
      if (tokens.length === 0) return true;
      const haystack = [r.name, r.code, r.operator_name, r.origin, r.destination, ...(r.via ?? []), r.headway_text, r.operates]
        .join(" ")
        .toLowerCase();
      return tokens.every((t) => haystack.includes(t));
    });
    return sortByNextDeparture(list);
  }, [routes, kind, operator, tokens]);

  const hasFilters = kind !== "all" || operator !== "all" || query.length > 0;

  const resetFilters = () => {
    setSearch("");
    setParams(new URLSearchParams(), { replace: true });
  };

  const retry = () => {
    void poll.refresh();
  };

  const activeOperator = operators.find((o) => o.id === operator);

  return (
    <div className="page routes">
      {/* ---------- Header ---------- */}
      <header className="routes-head">
        <div className="routes-head__bar">
          <BackButton to="/" label="Back to home" />
          <span className="routes-head__eyebrow">
            <LiveDot /> Live times
          </span>
        </div>
        <h1 className="routes-title">Find a bus</h1>
        <p className="routes-sub">Every route, stop and fare in one place. Tap a route for times, stops and your live map.</p>
      </header>

      {/* ---------- Search ---------- */}
      <div className="routes-search">
        <Search size={18} aria-hidden="true" className="routes-search__icon" />
        <label htmlFor="routes-search-input" className="sr-only">
          Search routes by name, stop or operator
        </label>
        <input
          id="routes-search-input"
          type="search"
          className="routes-search__input"
          placeholder="Route, stop or operator…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          autoComplete="off"
          enterKeyHint="search"
        />
        {search && (
          <button type="button" className="routes-search__clear" onClick={() => setSearch("")} aria-label="Clear search">
            <X size={15} aria-hidden="true" />
          </button>
        )}
      </div>

      {/* ---------- Filters ---------- */}
      <div className="routes-filters">
        <SegmentedControl
          options={KIND_OPTIONS}
          value={kind}
          onChange={(value) => updateParams({ kind: value })}
          ariaLabel="Filter routes by type"
        />
        <div className="filter-row routes-opchips" role="group" aria-label="Filter routes by operator">
          <button
            type="button"
            className={`chip routes-chip ${operator === "all" ? "chip--active" : ""}`}
            aria-pressed={operator === "all"}
            onClick={() => updateParams({ operator: "all" })}
          >
            All operators
          </button>
          {operators.map((op) => {
            const active = operator === op.id;
            return (
              <button
                key={op.id}
                type="button"
                className={`chip routes-chip ${active ? "chip--active" : ""}`}
                aria-pressed={active}
                onClick={() => updateParams({ operator: op.id })}
              >
                <span
                  className="routes-chip__dot"
                  style={{ background: active ? "var(--amber)" : op.color }}
                  aria-hidden="true"
                />
                {op.name}
              </button>
            );
          })}
        </div>
      </div>

      {/* ---------- Result meta ---------- */}
      {routes && (
        <div className="routes-meta">
          <span className="routes-meta__count" aria-live="polite">
            {filtered.length} {filtered.length === 1 ? "route" : "routes"}
            {hasFilters && routes.length !== filtered.length ? ` of ${routes.length}` : ""}
          </span>
          <span className="routes-meta__sort">
            <Clock size={12} aria-hidden="true" /> Next bus first
          </span>
        </div>
      )}

      {routes && poll.error && (
        <div className="routes-warn" role="status">
          <WifiOff size={14} aria-hidden="true" />
          <span className="grow">Live times paused — showing the last update.</span>
          <button type="button" className="routes-warn__retry" onClick={retry}>
            Retry
          </button>
        </div>
      )}

      {/* ---------- Body ---------- */}
      {!routes && poll.error && (
        <div className="routes-state-card">
          <ErrorState
            title="We couldn't load the routes"
            message={poll.error.message || "Check your connection and try again."}
            onRetry={retry}
          />
        </div>
      )}

      {!routes && !poll.error && <RoutesSkeleton />}

      {routes && routes.length === 0 && (
        <div className="routes-state-card">
          <EmptyState
            icon={<Bus size={24} />}
            title="No routes on the road yet"
            description="Bus operators haven't added routes to this demo yet. Check back soon."
          />
        </div>
      )}

      {routes && routes.length > 0 && filtered.length === 0 && (
        <div className="routes-state-card">
          <EmptyState
            icon={<SearchX size={24} />}
            title={query ? `No routes match “${search.trim()}”` : "No routes match these filters"}
            description={
              activeOperator
                ? `We couldn't find a ${kind === "long_distance" ? "long-distance" : kind === "local" ? "local " : ""}route for ${activeOperator.name}${
                    query ? ` matching “${search.trim()}”` : ""
                  }. Try a different stop name, or clear your filters to see every route.`
                : "Try a stop name like “Polokwane CBD”, “Seshego” or “Mankweng”, or clear your filters to see every route."
            }
            action={
              <Button variant="primary" icon={<RotateCcw size={15} />} onClick={resetFilters}>
                Reset search & filters
              </Button>
            }
          />
        </div>
      )}

      {routes && filtered.length > 0 && (
        <div className="routes-list">
          {filtered.map((r) => {
            const next = r.next_departure_minutes;
            const isLong = r.kind === "long_distance";
            return (
              <Link
                key={r.id}
                to={`/routes/${r.id}`}
                className="routes-card"
                style={{ "--route-color": r.color } as CSSProperties}
                aria-label={`${r.code} ${r.name}, ${r.operator_name}. ${
                  next === null ? "No bus running right now" : `Next bus ${formatEta(next)}`
                }. ${formatCredits(r.fare_credits)}. View route`}
              >
                <div className="routes-card__top">
                  <RouteBadge code={r.code} color={r.color} />
                  <span className="routes-card__op">{r.operator_name}</span>
                  <span className="routes-card__tags">
                    {isLong && (
                      <Badge tone="violet" icon={<BusFront size={12} aria-hidden="true" />}>
                        Long-distance
                      </Badge>
                    )}
                    {r.alert_count > 0 && (
                      <Badge tone="amber" icon={<TriangleAlert size={12} aria-hidden="true" />}>
                        {r.alert_count} {r.alert_count === 1 ? "alert" : "alerts"}
                      </Badge>
                    )}
                  </span>
                </div>

                <div className="routes-card__heading">
                  <div className="routes-card__titles">
                    <h2 className="routes-card__name">{r.name}</h2>
                    <div className="routes-card__od">
                      <span>{r.origin}</span>
                      <ArrowRight size={13} aria-hidden="true" />
                      <span>{r.destination}</span>
                    </div>
                    {r.via && r.via.length > 0 && (
                      <p className="routes-card__via">
                        <span className="routes-card__via-label">via</span> {r.via.join(" · ")}
                      </p>
                    )}
                  </div>
                  <span className="routes-card__chev" aria-hidden="true">
                    <ChevronRight size={19} />
                  </span>
                </div>

                <div className="routes-metrics">
                  <div className="routes-metric">
                    <span className="routes-metric__label">Next bus</span>
                    {next === null ? (
                      <span className="routes-metric__value routes-metric__value--none">None live</span>
                    ) : (
                      <span className="routes-metric__value routes-metric__value--eta">{formatEta(next)}</span>
                    )}
                    <span className="routes-metric__hint">{next === null ? "no bus running" : "at origin"}</span>
                  </div>
                  <div className="routes-metric">
                    <span className="routes-metric__label">Fare</span>
                    <span className="routes-metric__value">{formatCredits(r.fare_credits)}</span>
                    <span className="routes-metric__hint">{formatRand(r.fare_credits)}</span>
                  </div>
                  <div className="routes-metric">
                    <span className="routes-metric__label">Live buses</span>
                    <span className={`routes-metric__value ${r.live_buses === 0 ? "routes-metric__value--none" : ""}`}>
                      {r.live_buses === 0 ? "None" : `${r.live_buses} ${r.live_buses === 1 ? "bus" : "buses"}`}
                    </span>
                    <span className="routes-metric__hint">
                      <LiveDot /> {r.live_buses === 0 ? "not running" : "on the road"}
                    </span>
                  </div>
                </div>

                <div className="routes-card__foot">
                  {r.crowding ? (
                    <CrowdingPill crowding={r.crowding} />
                  ) : (
                    <span className="routes-card__none">No live bus to check</span>
                  )}
                  <span className="routes-card__meta">
                    <Clock size={13} aria-hidden="true" /> {r.headway_text}
                  </span>
                  <span className="routes-card__meta">
                    <Timer size={13} aria-hidden="true" /> {formatDuration(r.duration_minutes)}
                    {isLong ? "" : " ride"}
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      )}

      <p className="routes-foot">
        Limpopo pilot v0.2 · Demo: bus times and crowding come from a simulated demo feed, not real GPS or official schedules.
      </p>
    </div>
  );
}
