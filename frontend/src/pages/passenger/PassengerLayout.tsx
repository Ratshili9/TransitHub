import { NavLink, Outlet, useLocation } from "react-router-dom";
import { House, Map as MapIcon, UserRound, Wallet } from "lucide-react";

const TABS = [
  { to: "/", label: "Home", icon: House, end: true },
  { to: "/map", label: "Live map", icon: MapIcon },
  { to: "/wallet", label: "Wallet", icon: Wallet },
  { to: "/profile", label: "Profile", icon: UserRound },
];

/** Passenger shell: centred phone-width app frame + sticky bottom tab bar. */
export default function PassengerLayout() {
  const location = useLocation();
  // Checkout and boarding pass are focused flows — no bottom tabs.
  const hideNav = location.pathname.startsWith("/book/") || location.pathname.startsWith("/pass/");

  return (
    <div className="app-frame">
      <main>
        <Outlet />
      </main>
      {!hideNav && (
        <nav className="bottom-nav" aria-label="Main navigation">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            return (
              <NavLink
                key={tab.to}
                to={tab.to}
                end={tab.end}
                className={({ isActive }) => `bottom-nav__item ${isActive ? "is-active" : ""}`}
              >
                <span className="bottom-nav__icon">
                  <Icon aria-hidden="true" />
                </span>
                <span>{tab.label}</span>
              </NavLink>
            );
          })}
        </nav>
      )}
    </div>
  );
}
