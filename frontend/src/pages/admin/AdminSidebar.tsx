import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  Building2,
  BusFront,
  ClipboardList,
  Flag,
  Info,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  Megaphone,
  Radio,
  ShieldCheck,
} from "lucide-react";
import { Logo } from "../../components/ui";
import { ADMIN_VIEW_ORDER, VIEW_COPY, type AdminView } from "./adminMeta";

const NAV_ICONS: Record<AdminView, ReactNode> = {
  overview: <LayoutDashboard size={18} aria-hidden="true" />,
  operators: <Building2 size={18} aria-hidden="true" />,
  ads: <Megaphone size={18} aria-hidden="true" />,
  regions: <MapIcon size={18} aria-hidden="true" />,
  reports: <Flag size={18} aria-hidden="true" />,
};

export interface AdminSidebarProps {
  view: AdminView;
  onNavigate: (view: AdminView) => void;
  openReports: number;
  operatorsTotal: number;
  liveRegions: number;
  regionTotal: number;
  signingOut: boolean;
  onSignOut: () => void;
}

/**
 * Deep ink/emerald owner sidebar. Collapses to a compact top bar under 960px
 * (brand row, horizontal section tabs, and a small footer with app links).
 */
export default function AdminSidebar({
  view,
  onNavigate,
  openReports,
  operatorsTotal,
  liveRegions,
  regionTotal,
  signingOut,
  onSignOut,
}: AdminSidebarProps) {
  return (
    <aside className="admin-side">
      <div className="admin-side__brandrow">
        <Logo size={34} light to="/admin" />
        <span className="admin-owner-chip admin-owner-chip--dark">
          <ShieldCheck size={13} aria-hidden="true" /> Platform owner
        </span>
      </div>

      <div className="admin-side__owner">
        <span className="admin-side__owner-eyebrow">Owner console</span>
        <span className="admin-side__owner-name">Full network access</span>
      </div>

      <nav className="admin-nav" aria-label="Owner console sections">
        <span className="admin-side__label">Console</span>
        {ADMIN_VIEW_ORDER.map((item) => {
          const active = view === item;
          const count = item === "reports" ? openReports : item === "operators" ? operatorsTotal : 0;
          return (
            <button
              key={item}
              type="button"
              className={`admin-nav__item ${active ? "is-active" : ""}`.trim()}
              aria-current={active ? "page" : undefined}
              aria-label={
                item === "reports" && count > 0
                  ? `Reports, ${count} open`
                  : item === "operators"
                    ? `Operators, ${count} total`
                    : VIEW_COPY[item].title
              }
              onClick={() => onNavigate(item)}
            >
              <span className="admin-nav__icon">{NAV_ICONS[item]}</span>
              <span className="admin-nav__label">{VIEW_COPY[item].title}</span>
              {item === "reports" && count > 0 && (
                <span className="admin-nav__count admin-nav__count--alert" aria-hidden="true">
                  {count}
                </span>
              )}
              {item === "operators" && count > 0 && (
                <span className="admin-nav__count" aria-hidden="true">
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="admin-side__pulse">
        <span className={`admin-side__pulse-dot ${liveRegions > 0 ? "is-live" : "is-idle"}`} aria-hidden="true" />
        <div className="admin-side__pulse-text">
          <span className="admin-side__pulse-title">
            {liveRegions > 0 ? `${liveRegions} of ${regionTotal} provinces live` : "No provinces live yet"}
          </span>
          <span className="admin-side__pulse-sub">
            {operatorsTotal} operator{operatorsTotal === 1 ? "" : "s"} on the platform
            <Radio size={11} aria-hidden="true" />
          </span>
        </div>
      </div>

      <div className="admin-side__foot">
        <div className="admin-side__demo">
          <Info size={13} aria-hidden="true" />
          <span>Demo data · Pilot v0.2</span>
        </div>
        <nav className="admin-side__links" aria-label="Other TransitHub apps">
          <Link to="/" className="admin-side__link">
            <BusFront size={14} aria-hidden="true" /> Passenger app
            <ArrowUpRight size={12} aria-hidden="true" className="admin-side__ext" />
          </Link>
          <Link to="/operator" className="admin-side__link">
            <Building2 size={14} aria-hidden="true" /> Operator sign-in
            <ArrowUpRight size={12} aria-hidden="true" className="admin-side__ext" />
          </Link>
          <Link to="/driver" className="admin-side__link">
            <ClipboardList size={14} aria-hidden="true" /> Driver sign-in
            <ArrowUpRight size={12} aria-hidden="true" className="admin-side__ext" />
          </Link>
        </nav>
        <button
          type="button"
          className="admin-signout"
          onClick={onSignOut}
          disabled={signingOut}
          aria-label="Sign out of the owner console"
        >
          {signingOut ? (
            <span className="admin-signout__spin" aria-hidden="true" />
          ) : (
            <LogOut size={15} aria-hidden="true" />
          )}
          <span>{signingOut ? "Signing out…" : "Sign out"}</span>
        </button>
      </div>
    </aside>
  );
}
