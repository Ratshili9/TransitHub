import { useEffect } from "react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import { Compass, Home as HomeIcon } from "lucide-react";
import PassengerLayout from "./pages/passenger/PassengerLayout";
import HomePage from "./pages/passenger/HomePage";
import RoutesPage from "./pages/passenger/RoutesPage";
import RouteDetailPage from "./pages/passenger/RouteDetailPage";
import MapPage from "./pages/passenger/MapPage";
import BookPage from "./pages/passenger/BookPage";
import PassPage from "./pages/passenger/PassPage";
import WalletPage from "./pages/passenger/WalletPage";
import ProfilePage from "./pages/passenger/ProfilePage";
import GuidePage from "./pages/passenger/GuidePage";
import AlertsPage from "./pages/passenger/AlertsPage";
import OperatorProfilePage from "./pages/passenger/OperatorProfilePage";
import AdminApp from "./pages/admin/AdminApp";
import DriverLayout from "./pages/driver/DriverLayout";
import DriverHomePage from "./pages/driver/DriverHomePage";
import DriverTripPage from "./pages/driver/DriverTripPage";
import OperatorApp from "./pages/operator/OperatorApp";

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

function NotFound() {
  return (
    <div className="app-frame">
      <main>
        <div className="page" style={{ paddingTop: 80 }}>
          <div className="state">
            <div className="state__icon">
              <Compass size={26} />
            </div>
            <div className="state__title">This stop doesn't exist</div>
            <div className="state__desc">
              The page you're looking for has moved or never existed. Let's get you back on route.
            </div>
            <div className="state__action row" style={{ gap: 10 }}>
              <Link to="/" className="btn btn--primary">
                <HomeIcon size={16} /> Back to home
              </Link>
              <Link to="/routes" className="btn btn--secondary">
                Find a bus
              </Link>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <>
      <ScrollToTop />
      <Routes>
        <Route element={<PassengerLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/routes" element={<RoutesPage />} />
          <Route path="/routes/:routeId" element={<RouteDetailPage />} />
          <Route path="/map" element={<MapPage />} />
          <Route path="/book/:routeId" element={<BookPage />} />
          <Route path="/pass/:passId" element={<PassPage />} />
          <Route path="/wallet" element={<WalletPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/guide" element={<GuidePage />} />
          <Route path="/alerts" element={<AlertsPage />} />
          <Route path="/operators/:operatorId" element={<OperatorProfilePage />} />
        </Route>
        <Route path="/driver" element={<DriverLayout />}>
          <Route index element={<DriverHomePage />} />
          <Route path="trip/:tripId" element={<DriverTripPage />} />
        </Route>
        <Route path="/operator" element={<OperatorApp />} />
        <Route path="/admin" element={<AdminApp />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}
