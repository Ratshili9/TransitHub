import {
  ArrowRight,
  Building2,
  BusFront,
  CheckCircle2,
  Coins,
  Flag,
  Map as MapIcon,
  MapPinned,
  Megaphone,
  Power,
  PowerOff,
  Sparkles,
  Ticket,
  UserPlus,
  Users,
} from "lucide-react";
import { Button, EmptyState } from "../../components/ui";
import type { AdminOperatorSummary, AdminOverview as AdminOverviewData } from "../../lib/types";
import { formatNumber, formatRelative, formatTime } from "../../lib/format";
import {
  adStatusInfo,
  adScheduleLabel,
  countLabel,
  kindLabel,
  nextRegions,
  operatorStatusInfo,
  reportCategoryInfo,
  sortRegions,
  type AdminView,
  type ToastTone,
} from "./adminMeta";
import {
  AdStatusBadge,
  AdminDemoNote,
  KpiCard,
  OperatorStatusBadge,
  OperatorTile,
  ReportStatusBadge,
  alertTone,
  alertTypeIcon,
  categoryIcon,
  CopyCodeButton,
} from "./adminUi";

export interface AdminOverviewProps {
  data: AdminOverviewData;
  now: number;
  onNavigate: (view: AdminView) => void;
  onOnboard: () => void;
  onNewAd: () => void;
  onToggleOperator: (operator: AdminOperatorSummary) => void;
  showToast: (message: string, tone?: ToastTone) => void;
}

/** Overview: owner briefing, 8 KPIs, operators table, recent reports, rollout and alerts. */
export default function AdminOverview({
  data,
  now,
  onNavigate,
  onOnboard,
  onNewAd,
  onToggleOperator,
  showToast,
}: AdminOverviewProps) {
  const kpis = data.kpis;
  const operators = data.operators ?? [];
  const regions = sortRegions(data.regions ?? []);
  const recentReports = (data.recent_reports ?? []).slice(0, 5);
  const alerts = (data.active_alerts ?? []).slice(0, 5);
  const liveRegions = regions.filter((region) => region.status === "live");
  const liveNames = liveRegions.map((region) => region.name);
  const next = nextRegions(regions, 3);
  const upcoming = regions.length - liveRegions.length;
  const activeAds = (data.ads ?? []).filter((ad) => adStatusInfo(ad, now).key === "active").length;

  const briefTitle =
    liveNames.length === 0
      ? "No province is live yet."
      : `${liveNames.join(" & ")} ${liveNames.length === 1 ? "is" : "are"} live.`;
  const briefSub = [
    `${countLabel(kpis.operators_active, "operator")} active`,
    `${countLabel(kpis.active_trips, "trip")} on the road right now`,
    kpis.open_reports > 0 ? `${countLabel(kpis.open_reports, "open report")} to review` : "no open reports",
  ].join(" · ");

  return (
    <div className="admin-view admin-overview">
      {/* Owner briefing + quick actions */}
      <section className="admin-brief" aria-labelledby="ov-brief-title">
        <div className="admin-brief__glow" aria-hidden="true" />
        <div className="admin-brief__main">
          <span className="admin-brief__eyebrow">
            <Sparkles size={13} aria-hidden="true" /> Owner briefing
          </span>
          <h2 className="admin-brief__title" id="ov-brief-title">
            {briefTitle}
          </h2>
          <p className="admin-brief__sub">{briefSub}.</p>
        </div>
        <div className="admin-brief__actions">
          <Button variant="amber" icon={<UserPlus size={16} aria-hidden="true" />} onClick={onOnboard}>
            Onboard operator
          </Button>
          <Button
            variant="secondary"
            className="admin-btn-on-dark"
            icon={<Megaphone size={16} aria-hidden="true" />}
            onClick={onNewAd}
          >
            New ad
          </Button>
          <Button
            variant="secondary"
            className="admin-btn-on-dark"
            icon={<MapIcon size={16} aria-hidden="true" />}
            onClick={() => onNavigate("regions")}
          >
            Manage regions
          </Button>
        </div>
      </section>

      {/* KPIs */}
      <section className="admin-kpis" aria-label="Network at a glance">
        <KpiCard
          label="Operators"
          value={formatNumber(kpis.operators_active)}
          suffix={`/ ${formatNumber(kpis.operators_total)}`}
          hint="Active of total operators"
          icon={<Building2 size={19} />}
          tone="brand"
          onClick={() => onNavigate("operators")}
          linkLabel="Manage operators"
        />
        <KpiCard
          label="Active trips"
          value={formatNumber(kpis.active_trips)}
          hint={`${formatNumber(kpis.buses)} buses · ${formatNumber(kpis.routes)} routes`}
          icon={<BusFront size={19} />}
          tone="info"
        />
        <KpiCard
          label="Passengers today"
          value={formatNumber(kpis.passengers_today)}
          hint="Riders across all operators"
          icon={<Users size={19} />}
          tone="brand"
        />
        <KpiCard
          label="Passes sold"
          value={formatNumber(kpis.passes_sold_today)}
          hint="Boarding passes sold today"
          icon={<Ticket size={19} />}
          tone="amber"
        />
        <KpiCard
          label="Credits redeemed"
          value={formatNumber(kpis.credits_redeemed_today)}
          hint={`≈ R${formatNumber(kpis.credits_redeemed_today)} in demo fares`}
          icon={<Coins size={19} />}
          tone="amber"
        />
        <KpiCard
          label="Open reports"
          value={formatNumber(kpis.open_reports)}
          hint={kpis.open_reports > 0 ? "Waiting for review" : "All caught up"}
          icon={<Flag size={19} />}
          tone={kpis.open_reports > 0 ? "danger" : "brand"}
          onClick={() => onNavigate("reports")}
          linkLabel="Review reports"
        />
        <KpiCard
          label="Active ads"
          value={formatNumber(kpis.active_ads)}
          hint="In Sponsored on passenger Home"
          icon={<Megaphone size={19} />}
          tone="violet"
          onClick={() => onNavigate("ads")}
          linkLabel="Manage ads"
        />
        <KpiCard
          label="Live regions"
          value={formatNumber(kpis.live_regions)}
          suffix={`/ ${formatNumber(regions.length || 9)}`}
          hint="Provinces live for riders"
          icon={<MapPinned size={19} />}
          tone="brand"
          onClick={() => onNavigate("regions")}
          linkLabel="Manage rollout"
        />
      </section>

      {/* Operators table */}
      <section className="admin-panel admin-panel--flush" aria-labelledby="ov-operators-title">
        <div className="admin-panel__head admin-panel__head--padded">
          <div>
            <h2 className="admin-panel__title" id="ov-operators-title">
              Operators
            </h2>
            <p className="admin-panel__sub">
              {operators.length === 0
                ? "No companies on TransitHub yet."
                : `${countLabel(operators.length, "company", "companies")} on TransitHub — live, hidden or suspended.`}
            </p>
          </div>
          <button type="button" className="admin-linkbtn" onClick={() => onNavigate("operators")}>
            Manage operators <ArrowRight size={14} aria-hidden="true" />
          </button>
        </div>

        {operators.length === 0 ? (
          <EmptyState
            icon={<Building2 size={24} />}
            title="No operators yet"
            description="Onboard the first bus company to start filling the network."
            action={
              <Button variant="primary" icon={<UserPlus size={16} aria-hidden="true" />} onClick={onOnboard}>
                Onboard operator
              </Button>
            }
          />
        ) : (
          <div className="admin-tablewrap">
            <table className="admin-optable">
              <caption className="sr-only">
                Operators on TransitHub with status, network size, riders today and open reports
              </caption>
              <thead>
                <tr>
                  <th scope="col">Operator</th>
                  <th scope="col">Status</th>
                  <th scope="col" className="is-num">
                    Routes
                  </th>
                  <th scope="col" className="is-num">
                    Buses
                  </th>
                  <th scope="col" className="is-num">
                    Drivers
                  </th>
                  <th scope="col" className="is-num">
                    Riders today
                  </th>
                  <th scope="col" className="is-num">
                    Open reports
                  </th>
                  <th scope="col" className="is-actions">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {operators.map((op) => {
                  const status = operatorStatusInfo(op);
                  const suspended = op.status === "suspended";
                  return (
                    <tr key={op.id} className={suspended ? "is-suspended" : undefined}>
                      <th scope="row" className="admin-optable__opcell">
                        <OperatorTile name={op.name} color={op.color} size="sm" />
                        <span className="admin-optable__optext">
                          <button
                            type="button"
                            className="admin-optable__name"
                            onClick={() => onNavigate("operators")}
                            aria-label={`Manage ${op.name} in Operators`}
                            title={`Open ${op.name} in Operators`}
                          >
                            {op.name}
                          </button>
                          <span className="admin-optable__sub">
                            {op.province} · {kindLabel(op.kind)}
                          </span>
                        </span>
                      </th>
                      <td>
                        <span className="admin-statuscell">
                          <OperatorStatusBadge operator={op} />
                          {op.status === "active" && !op.live && (
                            <span className="admin-statuscell__sub">Region coming soon</span>
                          )}
                          {suspended && <span className="admin-statuscell__sub">Sign-in blocked</span>}
                        </span>
                      </td>
                      <td className="is-num">{formatNumber(op.routes_count)}</td>
                      <td className="is-num">{formatNumber(op.buses_count)}</td>
                      <td className="is-num">{formatNumber(op.drivers_count)}</td>
                      <td className="is-num">{formatNumber(op.passengers_today)}</td>
                      <td className={`is-num ${op.open_reports > 0 ? "is-warn" : ""}`}>
                        {formatNumber(op.open_reports)}
                      </td>
                      <td className="is-actions">
                        <span className="admin-rowactions">
                          <CopyCodeButton
                            code={op.access_code}
                            name={op.name}
                            showToast={showToast}
                            compact
                            label="Copy access code"
                          />
                          {suspended ? (
                            <button
                              type="button"
                              className="admin-iconbtn admin-iconbtn--go"
                              onClick={() => onToggleOperator(op)}
                              aria-label={`Activate ${op.name}`}
                              title={`Activate ${op.name}`}
                            >
                              <Power size={16} aria-hidden="true" />
                            </button>
                          ) : (
                            <button
                              type="button"
                              className="admin-iconbtn admin-iconbtn--warn"
                              onClick={() => onToggleOperator(op)}
                              aria-label={`Suspend ${op.name}`}
                              title={`Suspend ${op.name}`}
                            >
                              <PowerOff size={16} aria-hidden="true" />
                            </button>
                          )}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        <div className="admin-panel__footnote">
          <span>
            <strong>Live</strong> = visible to riders · <strong>Hidden</strong> = region still coming soon ·{" "}
            <strong>Suspended</strong> = sign-in blocked. {activeAds > 0 ? `${countLabel(activeAds, "ad")} running today.` : ""}
          </span>
        </div>
      </section>

      {/* Reports + rollout/alerts */}
      <div className="admin-grid-2">
        <section className="admin-panel" aria-labelledby="ov-reports-title">
          <div className="admin-panel__head">
            <div>
              <h2 className="admin-panel__title" id="ov-reports-title">
                Recent reports
              </h2>
              <p className="admin-panel__sub">The newest rider concerns across all operators.</p>
            </div>
            <button type="button" className="admin-linkbtn" onClick={() => onNavigate("reports")}>
              View all reports <ArrowRight size={14} aria-hidden="true" />
            </button>
          </div>

          {recentReports.length === 0 ? (
            <div className="admin-quiet">
              <span className="admin-quiet__icon">
                <CheckCircle2 size={18} aria-hidden="true" />
              </span>
              <div>
                <strong>No reports yet</strong>
                <p>When riders report a concern, it will show up here.</p>
              </div>
            </div>
          ) : (
            <ul className="admin-recentreports">
              {recentReports.map((report) => {
                const cat = reportCategoryInfo(report.category);
                const open = report.status === "open";
                return (
                  <li key={report.id} className={`admin-recentreport ${open ? "is-open" : ""}`.trim()}>
                    <div className="admin-recentreport__top">
                      <span className={`admin-recentreport__icon admin-recentreport__icon--${cat.tone}`}>
                        {categoryIcon(report.category, 16)}
                      </span>
                      <div className="admin-recentreport__headtext">
                        <div className="admin-recentreport__catline">
                          <span className="admin-recentreport__cat">{cat.label}</span>
                          <span className="admin-recentreport__ref mono">{report.reference}</span>
                        </div>
                        <div className="admin-recentreport__meta">
                          {report.operator_name}
                          {report.driver_name ? ` · ${report.driver_name}` : ""}
                          {report.route_code ? ` · ${report.route_code}` : ""} ·{" "}
                          {formatRelative(report.created_at, now)}
                        </div>
                      </div>
                      <ReportStatusBadge report={report} />
                    </div>
                    <p className="admin-recentreport__msg">{report.message}</p>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <div className="admin-col">
          {/* Rollout mini card */}
          <section className="admin-panel admin-rollout" aria-labelledby="ov-rollout-title">
            <div className="admin-panel__head">
              <div>
                <h2 className="admin-panel__title" id="ov-rollout-title">
                  Rollout
                </h2>
                <p className="admin-panel__sub">Where riders can use TransitHub today.</p>
              </div>
              <button type="button" className="admin-linkbtn" onClick={() => onNavigate("regions")}>
                Regions <ArrowRight size={14} aria-hidden="true" />
              </button>
            </div>

            <div className="admin-rollout__summary">
              <div className="admin-rollout__count">
                <span className="admin-rollout__num">{liveRegions.length}</span>
                <span className="admin-rollout__of">of {regions.length || 9} provinces live</span>
              </div>
              <div
                className="admin-rollout__bar"
                role="img"
                aria-label={`${liveRegions.length} of ${regions.length || 9} provinces are live`}
              >
                {regions.map((region) => (
                  <span
                    key={region.id}
                    className={`admin-rollout__seg ${region.status === "live" ? "is-live" : ""}`.trim()}
                  />
                ))}
              </div>
            </div>

            <ul className="admin-rollout__pills" aria-label="Province rollout status">
              {regions.map((region) => {
                const live = region.status === "live";
                return (
                  <li
                    key={region.id}
                    className={`admin-rollout__pill ${live ? "is-live" : ""}`.trim()}
                    title={`${region.name} — ${live ? "Live now" : "Coming soon"}`}
                  >
                    <span className="admin-rollout__pill-dot" aria-hidden="true" />
                    <span>{region.name}</span>
                    <span className="sr-only"> — {live ? "Live now" : "Coming soon"}</span>
                  </li>
                );
              })}
            </ul>
            <div className="admin-rollout__legend" aria-hidden="true">
              <span>
                <i className="admin-rollout__lg-dot is-live" /> Live now
              </span>
              <span>
                <i className="admin-rollout__lg-dot" /> Coming soon
              </span>
            </div>
            <p className="admin-rollout__next">
              {next.length > 0 ? (
                <>
                  <strong>Next up:</strong> {next.map((region) => region.name).join(" → ")}
                  {upcoming > next.length ? `, then ${upcoming - next.length} more` : ""}.
                </>
              ) : (
                "Every province is live. Nice work."
              )}
            </p>
          </section>

          {/* Active alerts */}
          <section className="admin-panel" aria-labelledby="ov-alerts-title">
            <div className="admin-panel__head">
              <div>
                <h2 className="admin-panel__title" id="ov-alerts-title">
                  Active alerts
                </h2>
                <p className="admin-panel__sub">Newest service alerts across all operators.</p>
              </div>
              <span className="admin-countpill">{alerts.length > 0 ? `${alerts.length} active` : "None active"}</span>
            </div>

            {alerts.length === 0 ? (
              <div className="admin-quiet">
                <span className="admin-quiet__icon admin-quiet__icon--ok">
                  <CheckCircle2 size={18} aria-hidden="true" />
                </span>
                <div>
                  <strong>No active alerts</strong>
                  <p>The network is quiet — nothing is being flagged to riders right now.</p>
                </div>
              </div>
            ) : (
              <ul className="admin-alertlist">
                {alerts.map((alert) => {
                  const tone = alertTone(alert.severity);
                  return (
                    <li key={alert.id} className={`admin-alertrow admin-alertrow--${tone}`}>
                      <span className="admin-alertrow__icon" aria-hidden="true">
                        {alertTypeIcon(alert.type, 16)}
                      </span>
                      <div className="admin-alertrow__body">
                        <div className="admin-alertrow__top">
                          <span className="admin-alertrow__title">{alert.title}</span>
                          {alert.route_code && <span className="admin-routechip">{alert.route_code}</span>}
                        </div>
                        <p className="admin-alertrow__msg">{alert.message}</p>
                        <div className="admin-alertrow__meta">
                          <span>{alert.operator_name}</span>
                          <span aria-hidden="true">·</span>
                          <span>{formatRelative(alert.created_at, now)}</span>
                          {alert.expires_at && (
                            <>
                              <span aria-hidden="true">·</span>
                              <span>Ends {formatTime(alert.expires_at)}</span>
                            </>
                          )}
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </div>
      </div>

      <AdminDemoNote>
        Live figures refresh every 3 seconds while this tab is visible. Buses, riders, ratings, ads and reports are
        demo data for the Limpopo pilot.
      </AdminDemoNote>
    </div>
  );
}
