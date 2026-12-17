import { Link, Outlet } from "react-router-dom";
import { ArrowUpRight, Bus } from "lucide-react";
import { Logo } from "../../components/ui";
import "../../styles/driver.css";

/**
 * Dark, one-thumb driver shell. No bottom tabs: the console is a focused tool.
 * (Owned by the Driver agent — adjust freely, keep the brand top bar.)
 */
export default function DriverLayout() {
  return (
    <div className="driver-viewport">
      <div className="driver-root">
        <header className="driver-topbar">
          <div className="row" style={{ gap: 10 }}>
            <Logo size={30} light to="/" />
            <span className="driver-topbar__chip">
              <Bus size={12} aria-hidden="true" /> Driver
            </span>
          </div>
          <Link
            to="/"
            className="row text-xs strong driver-topbar__link"
            style={{ color: "var(--ink-2)", gap: 4, textDecoration: "none", minHeight: 44, padding: "0 2px" }}
            aria-label="Open the passenger app"
          >
            Passenger app <ArrowUpRight size={14} aria-hidden="true" />
          </Link>
        </header>
        <main>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
