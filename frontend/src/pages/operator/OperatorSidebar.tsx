import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  BellRing,
  BusFront,
  Check,
  ChevronDown,
  ClipboardList,
  Info,
  LayoutDashboard,
  Route as RouteIcon,
} from "lucide-react";
import { Logo } from "../../components/ui";
import type { Operator } from "../../lib/types";
import { initialOf, type OpView } from "./operatorMeta";

const NAV_ITEMS: { id: OpView; label: string; icon: ReactNode }[] = [
  { id: "overview", label: "Overview", icon: <LayoutDashboard size={18} aria-hidden="true" /> },
  { id: "fleet", label: "Fleet", icon: <BusFront size={18} aria-hidden="true" /> },
  { id: "routes", label: "Routes", icon: <RouteIcon size={18} aria-hidden="true" /> },
  { id: "alerts", label: "Alerts", icon: <BellRing size={18} aria-hidden="true" /> },
];

interface ChromeProps {
  operators: Operator[];
  operatorId: string;
  operator: Operator;
  view: OpView;
  alertCount: number;
  onSelectView: (view: OpView) => void;
  onSelectOperator: (operatorId: string) => void;
}

function OperatorNav({
  view,
  alertCount,
  onSelectView,
}: Pick<ChromeProps, "view" | "alertCount" | "onSelectView">) {
  return (
    <>
      {NAV_ITEMS.map((item) => {
        const active = view === item.id;
        const count = item.id === "alerts" ? alertCount : 0;
        return (
          <button
            key={item.id}
            type="button"
            className={`op-nav__item ${active ? "is-active" : ""}`.trim()}
            aria-current={active ? "page" : undefined}
            aria-label={item.id === "alerts" && count > 0 ? `Alerts, ${count} active` : item.label}
            onClick={() => onSelectView(item.id)}
          >
            {item.icon}
            <span>{item.label}</span>
            {item.id === "alerts" && count > 0 && (
              <span className="op-nav__count" aria-hidden="true">
                {count}
              </span>
            )}
          </button>
        );
      })}
    </>
  );
}

function PilotFooter({ className = "" }: { className?: string }) {
  return (
    <div className={`op-side__foot ${className}`.trim()}>
      <div className="op-side__demo">
        <Info size={14} aria-hidden="true" />
        <span>Demo data — simulated buses, fictional operators and demo credits. Not real schedules.</span>
      </div>
      <nav className="op-side__links" aria-label="Other TransitHub apps">
        <Link to="/" className="op-side__link">
          <BusFront size={15} aria-hidden="true" /> Open passenger app
          <ArrowUpRight size={14} aria-hidden="true" className="op-side__ext" />
        </Link>
        <Link to="/driver" className="op-side__link">
          <ClipboardList size={15} aria-hidden="true" /> Driver console
          <ArrowUpRight size={14} aria-hidden="true" className="op-side__ext" />
        </Link>
      </nav>
      <div className="op-side__meta">Demo data · Pilot v0.1</div>
    </div>
  );
}

/** Desktop sidebar: brand, operator switcher, section nav, pilot footer. */
export function OperatorSidebar({
  operators,
  operatorId,
  operator,
  view,
  alertCount,
  onSelectView,
  onSelectOperator,
}: ChromeProps) {
  return (
    <aside className="op-sidebar">
      <div className="op-side__brand">
        <Logo size={34} to="/operator" />
        <span className="op-side__tag">Operations</span>
      </div>

      <div className="op-switch">
        <div className="op-side__label" id="op-switch-label">
          Operator workspace
        </div>
        <div className="op-switch__list" role="group" aria-labelledby="op-switch-label">
          {operators.map((op) => {
            const active = op.id === operatorId;
            const meta = op.kind === "long_distance" ? "Long-distance coach" : op.kind === "mixed" ? "Mixed network" : "Local city bus";
            const fullMeta = `${op.tagline ? `${op.tagline} · ` : ""}${meta} · ${op.operating_area}`;
            return (
              <button
                key={op.id}
                type="button"
                className={`op-switch__btn ${active ? "is-active" : ""}`.trim()}
                aria-pressed={active}
                onClick={() => {
                  if (!active) onSelectOperator(op.id);
                }}
                title={`${op.name} — ${fullMeta}. Switch workspace.`}
              >
                <span className="op-switch__initial" style={{ background: op.color }} aria-hidden="true">
                  {initialOf(op.short_name)}
                </span>
                <span className="op-switch__text">
                  <span className="op-switch__name">{op.name}</span>
                  <span className="op-switch__meta">{meta}</span>
                </span>
                {active && <Check size={15} className="op-switch__check" aria-hidden="true" />}
              </button>
            );
          })}
        </div>
        <p className="op-switch__current">
          Viewing <strong>{operator.name}</strong> — switching reloads this workspace.
        </p>
      </div>

      <nav className="op-nav" aria-label="Operator sections">
        <div className="op-side__label">Monitor &amp; manage</div>
        <OperatorNav view={view} alertCount={alertCount} onSelectView={onSelectView} />
      </nav>

      <PilotFooter />
    </aside>
  );
}

/** Collapsed top bar under 960px: logo + operator select + horizontal tab nav. */
export function OperatorMobileBar({
  operators,
  operatorId,
  operator,
  view,
  alertCount,
  onSelectView,
  onSelectOperator,
}: ChromeProps) {
  return (
    <header className="op-mobilebar">
      <div className="op-mobilebar__row">
        <Logo size={30} to="/operator" />
        <label className="op-mobileswitch">
          <span className="op-mobileswitch__initial" style={{ background: operator.color }} aria-hidden="true">
            {initialOf(operator.short_name)}
          </span>
          <span className="sr-only">Operator workspace</span>
          <select
            className="op-mobileswitch__select"
            value={operatorId}
            onChange={(event) => onSelectOperator(event.target.value)}
            aria-label="Switch operator workspace"
          >
            {operators.map((op) => (
              <option key={op.id} value={op.id}>
                {op.short_name}
              </option>
            ))}
          </select>
          <ChevronDown size={14} aria-hidden="true" className="op-mobileswitch__chev" />
        </label>
      </div>
      <nav className="op-mobilebar__nav" aria-label="Operator sections">
        <OperatorNav view={view} alertCount={alertCount} onSelectView={onSelectView} />
      </nav>
    </header>
  );
}

export { PilotFooter };
