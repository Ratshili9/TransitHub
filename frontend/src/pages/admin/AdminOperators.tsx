import { Link } from "react-router-dom";
import {
  ArrowRight,
  ArrowUpRight,
  Building2,
  CheckCircle2,
  EyeOff,
  KeyRound,
  Power,
  PowerOff,
  Radio,
  ShieldOff,
  UserPlus,
} from "lucide-react";
import { Button, EmptyState } from "../../components/ui";
import type { AdminOperatorSummary, AdminOverview } from "../../lib/types";
import { formatNumber } from "../../lib/format";
import {
  countLabel,
  kindLabel,
  operatorStatusInfo,
  operatorSummaryCounts,
  type AdminView,
  type ToastTone,
} from "./adminMeta";
import { AdminDemoNote, CopyCodeButton, OperatorStatusBadge, OperatorTile } from "./adminUi";

export interface AdminOperatorsProps {
  overview: AdminOverview;
  onOnboard: () => void;
  onToggleOperator: (operator: AdminOperatorSummary) => void;
  onRotateCode: (operator: AdminOperatorSummary) => void;
  onNavigate: (view: AdminView) => void;
  showToast: (message: string, tone?: ToastTone) => void;
}

/**
 * Operators: onboarding entry point + a management card per company with
 * access-code copy, suspend/activate and code rotation.
 */
export default function AdminOperators({
  overview,
  onOnboard,
  onToggleOperator,
  onRotateCode,
  onNavigate,
  showToast,
}: AdminOperatorsProps) {
  const operators = overview.operators ?? [];
  const summary = operatorSummaryCounts(operators);

  return (
    <div className="admin-view admin-operators">
      <div className="admin-toolbar">
        <p className="admin-intro">
          Companies sign in at <Link to="/operator" className="admin-inlinelink">/operator</Link> with their company
          access code. Suspend a company to hide it from riders and block its team instantly.
        </p>
        <Button variant="primary" icon={<UserPlus size={17} aria-hidden="true" />} onClick={onOnboard}>
          Onboard operator
        </Button>
      </div>

      <section className="admin-summary" aria-label="Operator summary">
        <div className="admin-summary__cell">
          <span className="admin-summary__icon admin-summary__icon--brand" aria-hidden="true">
            <Building2 size={17} />
          </span>
          <div>
            <span className="admin-summary__label">Total operators</span>
            <span className="admin-summary__value">{formatNumber(summary.total)}</span>
            <span className="admin-summary__hint">On the platform</span>
          </div>
        </div>
        <div className="admin-summary__cell">
          <span className="admin-summary__icon admin-summary__icon--brand" aria-hidden="true">
            <CheckCircle2 size={17} />
          </span>
          <div>
            <span className="admin-summary__label">Active</span>
            <span className="admin-summary__value">{formatNumber(summary.active)}</span>
            <span className="admin-summary__hint">Can sign in</span>
          </div>
        </div>
        <div className="admin-summary__cell">
          <span className="admin-summary__icon admin-summary__icon--red" aria-hidden="true">
            <ShieldOff size={17} />
          </span>
          <div>
            <span className="admin-summary__label">Suspended</span>
            <span className="admin-summary__value">{formatNumber(summary.suspended)}</span>
            <span className="admin-summary__hint">Hidden and blocked</span>
          </div>
        </div>
        <div className="admin-summary__cell">
          <span className="admin-summary__icon admin-summary__icon--green" aria-hidden="true">
            <Radio size={17} />
          </span>
          <div>
            <span className="admin-summary__label">Live to riders</span>
            <span className="admin-summary__value">{formatNumber(summary.live)}</span>
            <span className="admin-summary__hint">
              {summary.hiddenActive > 0
                ? `${summary.hiddenActive} hidden by region rollout`
                : "Visible in the passenger app"}
            </span>
          </div>
        </div>
      </section>

      {operators.length === 0 ? (
        <section className="admin-panel">
          <EmptyState
            icon={<Building2 size={24} />}
            title="No operators on TransitHub yet"
            description="Onboard the first bus company. You can copy a demo starter network so they show up live straight away."
            action={
              <Button variant="primary" icon={<UserPlus size={16} aria-hidden="true" />} onClick={onOnboard}>
                Onboard operator
              </Button>
            }
          />
        </section>
      ) : (
        <ul className="admin-oplist">
          {operators.map((op) => {
            const status = operatorStatusInfo(op);
            const suspended = op.status === "suspended";
            const hidden = op.status === "active" && !op.live;
            return (
              <li key={op.id}>
                <article className={`admin-opcard ${suspended ? "is-suspended" : ""}`.trim()} aria-labelledby={`op-${op.id}-name`}>
                  <div className="admin-opcard__head">
                    <div className="admin-opcard__id">
                      <OperatorTile name={op.name} color={op.color} size="lg" />
                      <div className="admin-opcard__names">
                        <div className="admin-opcard__titleline">
                          <h2 className="admin-opcard__name" id={`op-${op.id}-name`}>
                            {op.name}
                          </h2>
                          <OperatorStatusBadge operator={op} />
                          {hidden && (
                            <span className="admin-flag admin-flag--amber">
                              <EyeOff size={12} aria-hidden="true" /> {op.province} coming soon
                            </span>
                          )}
                        </div>
                        <p className="admin-opcard__tagline">{op.tagline}</p>
                        <p className="admin-opcard__meta">
                          <span>{op.province}</span>
                          <span aria-hidden="true">·</span>
                          <span>{kindLabel(op.kind)}</span>
                          <span aria-hidden="true">·</span>
                          <span>{op.operating_area}</span>
                          <span aria-hidden="true">·</span>
                          <span>Since {op.since}</span>
                          <span aria-hidden="true">·</span>
                          <span>★ {Number(op.rating).toFixed(1)} demo rating</span>
                        </p>
                      </div>
                    </div>

                    <div className="admin-opcard__actions">
                      {suspended ? (
                        <Button
                          variant="primary"
                          icon={<Power size={15} aria-hidden="true" />}
                          onClick={() => onToggleOperator(op)}
                          aria-label={`Activate ${op.name}`}
                        >
                          Activate
                        </Button>
                      ) : (
                        <Button
                          variant="danger-soft"
                          icon={<PowerOff size={15} aria-hidden="true" />}
                          onClick={() => onToggleOperator(op)}
                          aria-label={`Suspend ${op.name}`}
                        >
                          Suspend
                        </Button>
                      )}
                      <Button
                        variant="secondary"
                        icon={<KeyRound size={15} aria-hidden="true" />}
                        onClick={() => onRotateCode(op)}
                        aria-label={`Rotate access code for ${op.name}`}
                      >
                        Rotate code
                      </Button>
                    </div>
                  </div>

                  {suspended && (
                    <div className="admin-opcard__banner admin-opcard__banner--red" role="note">
                      <ShieldOff size={15} aria-hidden="true" />
                      <span>
                        <strong>Suspended.</strong> {op.name} is hidden from riders and its team can&apos;t sign in.
                        Riders can&apos;t book its routes or see its buses. Reactivate to bring it back.
                      </span>
                    </div>
                  )}
                  {hidden && (
                    <div className="admin-opcard__banner admin-opcard__banner--amber" role="note">
                      <EyeOff size={15} aria-hidden="true" />
                      <span>
                        <strong>Hidden from riders.</strong> {op.province} is still coming soon, so this operator is
                        active and can sign in, but won&apos;t appear in the passenger app yet.{" "}
                        <button type="button" className="admin-inlinelink admin-inlinelink--btn" onClick={() => onNavigate("regions")}>
                          Switch {op.province} live in Regions
                          <ArrowRight size={13} aria-hidden="true" />
                        </button>
                      </span>
                    </div>
                  )}

                  <div className="admin-opcard__body">
                    <dl className="admin-opcard__stats">
                      <div>
                        <dt>Routes</dt>
                        <dd>{formatNumber(op.routes_count)}</dd>
                      </div>
                      <div>
                        <dt>Buses</dt>
                        <dd>{formatNumber(op.buses_count)}</dd>
                      </div>
                      <div>
                        <dt>Drivers</dt>
                        <dd>{formatNumber(op.drivers_count)}</dd>
                      </div>
                      <div>
                        <dt>Riders today</dt>
                        <dd>{formatNumber(op.passengers_today)}</dd>
                      </div>
                      <div>
                        <dt>Passes sold</dt>
                        <dd>{formatNumber(op.passes_sold_today)}</dd>
                      </div>
                      <div>
                        <dt>Open reports</dt>
                        <dd className={op.open_reports > 0 ? "is-warn" : undefined}>{formatNumber(op.open_reports)}</dd>
                      </div>
                    </dl>

                    <div className="admin-opcard__access">
                      <span className="admin-opcard__access-label" id={`op-${op.id}-code-label`}>
                        <KeyRound size={13} aria-hidden="true" /> Access code
                      </span>
                      <div className="admin-codebox">
                        <code className="admin-codebox__code mono" aria-labelledby={`op-${op.id}-code-label`}>
                          {op.access_code}
                        </code>
                        <CopyCodeButton code={op.access_code} name={op.name} showToast={showToast} />
                      </div>
                      <Link to="/operator" className="admin-textlink admin-opcard__signin">
                        Open operator sign-in <ArrowUpRight size={13} aria-hidden="true" />
                      </Link>
                    </div>
                  </div>
                </article>
              </li>
            );
          })}
        </ul>
      )}

      <AdminDemoNote>
        Demo data — operators, ratings, routes and riders are fictional. Rotating a code or suspending an operator
        signs out their active sessions immediately. {countLabel(operators.length, "company", "companies")} shown.
      </AdminDemoNote>
    </div>
  );
}
