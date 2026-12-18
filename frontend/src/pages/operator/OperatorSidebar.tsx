import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  BellRing,
  BusFront,
  CheckCircle2,
  ClipboardList,
  Flag,
  Info,
  LayoutDashboard,
  LogOut,
  Route as RouteIcon,
  UsersRound,
} from "lucide-react";
import { Logo } from "../../components/ui";
import type { Operator } from "../../lib/types";
import { initialOf, operatorKindLabel, type OpView } from "./operatorMeta";

const NAV_ITEMS: { id: OpView; label: string; icon: ReactNode }[] = [
  { id: "overview", label: "Overview", icon: <LayoutDashboard size={18} aria-hidden="true" /> },
  { id: "fleet", label: "Fleet", icon: <BusFront size={18} aria-hidden="true" /> },
  { id: "routes", label: "Routes", icon: <RouteIcon size={18} aria-hidden="true" /> },
  { id: "drivers", label: "Drivers", icon: <UsersRound size={18} aria-hidden="true" /> },
  { id: "reports", label: "Reports", icon: <Flag size={18} aria-hidden="true" /> },
  { id: "alerts", label: "Alerts", icon: <BellRing size={18} aria-hidden="true" /> },
];

interface ChromeProps {
  operator: Operator;
  view: OpView;
  alertCount: number;
  onSelectView: (view: OpView) => void;
  onSignOut: () => void;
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
      <div className="op-side__meta">Demo data · Pilot v0.2</div>
    </div>
  );
}

/** Desktop sidebar: brand, signed-in operator + sign out, six-section nav, pilot footer. */
export function OperatorSidebar({ operator, view, alertCount, onSelectView, onSignOut }: ChromeProps) {
  return (
    <aside className="op-sidebar">
      <div className="op-side__brand">
        <Logo size={34} to="/operator" />
        <span className="op-side__tag">Operations</span>
      </div>

      <div className="op-account">
        <div className="op-side__label">Signed in</div>
        <div className="op-account__card" style={{ borderColor: `color-mix(in srgb, ${operator.color} 28%, var(--line))` }}>
          <span
            className="op-account__initial"
            style={{ background: operator.color }}
            aria-hidden="true"
          >
            {initialOf(operator.name)}
          </span>
          <span className="op-account__text">
            <span className="op-account__name">{operator.name}</span>
            <span className="op-account__meta">
              {operatorKindLabel(operator.kind)} · {operator.operating_area}
            </span>
          </span>
        </div>
        <div className="op-account__row">
          <span className="op-account__signed">
            <CheckCircle2 size={14} aria-hidden="true" /> Signed in
          </span>
          <button type="button" className="op-signout" onClick={onSignOut} aria-label="Sign out of the operator dashboard">
            <LogOut size={14} aria-hidden="true" /> Sign out
          </button>
        </div>
        <p className="op-account__note">
          You're viewing only {operator.short_name}'s data. Sign out on shared devices.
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

/** Collapsed top bar under 960px: logo + signed-in operator + sign out + horizontal tab nav. */
export function OperatorMobileBar({ operator, view, alertCount, onSelectView, onSignOut }: ChromeProps) {
  return (
    <header className="op-mobilebar">
      <div className="op-mobilebar__row">
        <Logo size={30} to="/operator" />
        <div className="op-mobilebar__who">
          <span className="op-mobileop" title={`Signed in as ${operator.name}`}>
            <span
              className="op-mobileop__initial"
              style={{ background: operator.color }}
              aria-hidden="true"
            >
              {initialOf(operator.name)}
            </span>
            <span className="op-mobileop__name">{operator.short_name}</span>
            <CheckCircle2 size={13} className="op-mobileop__check" aria-hidden="true" />
          </span>
          <button
            type="button"
            className="op-mobilesignout"
            onClick={onSignOut}
            aria-label="Sign out of the operator dashboard"
            title="Sign out"
          >
            <LogOut size={16} aria-hidden="true" />
          </button>
        </div>
      </div>
      <nav className="op-mobilebar__nav" aria-label="Operator sections">
        <OperatorNav view={view} alertCount={alertCount} onSelectView={onSelectView} />
      </nav>
    </header>
  );
}

export { PilotFooter };
