import { BellRing, BusFront, Coins, Ticket, Timer, Users } from "lucide-react";
import { formatNumber, formatRand } from "../../lib/format";
import type { Operator, OperatorKpis } from "../../lib/types";
import { onTimeTone } from "./operatorMeta";

export default function KpiRow({
  kpis,
  operator,
  alertsCount,
}: {
  kpis: OperatorKpis;
  operator: Operator;
  alertsCount: number;
}) {
  const total = Math.max(kpis.total_buses, 0);
  const active = Math.max(0, kpis.active_buses);
  const pips = Math.max(total, 1);
  const allOnRoad = total > 0 && active >= total;
  const onTime = Math.max(0, Math.min(100, kpis.on_time_percent));
  const onTimeClass = onTimeTone(onTime);

  return (
    <section className="op-kpis" aria-label="Today's key figures">
      {/* Anchor card — operator-colour surface, fleet pips at a glance */}
      <article className="op-kpi op-kpi--hero" style={{ background: operator.color }}>
        <svg className="op-kpi__route" viewBox="0 0 140 96" aria-hidden="true" fill="none">
          <path
            d="M6 86 C 40 84 26 44 58 42 S 92 24 136 12"
            stroke="rgba(255,255,255,0.28)"
            strokeWidth="2"
            strokeLinecap="round"
            strokeDasharray="1 7"
          />
          <circle cx="58" cy="42" r="4" fill="rgba(255,255,255,0.55)" />
          <circle cx="136" cy="12" r="5" fill="#F4B23F" />
        </svg>
        <div className="op-kpi__top">
          <span className="op-kpi__label">Active buses</span>
          <span className="op-kpi__icon op-kpi__icon--onhero">
            <BusFront size={16} aria-hidden="true" />
          </span>
        </div>
        <div className="op-kpi__value">
          {formatNumber(active)}
          <span className="op-kpi__of">/ {formatNumber(total)}</span>
        </div>
        <div className="op-kpi__herofoot">
          <span className="op-pips" aria-hidden="true">
            {Array.from({ length: pips }).map((_, index) => (
              <i key={index} className={index < active ? "is-on" : ""} />
            ))}
          </span>
          <span className="op-kpi__hint">
            {allOnRoad
              ? `All ${formatNumber(total)} ${total === 1 ? "bus" : "buses"} on the road`
              : `${active} of ${total} buses on the road`}
          </span>
        </div>
      </article>

      <article className="op-kpi">
        <div className="op-kpi__top">
          <span className="op-kpi__label">Passengers today</span>
          <span className="op-kpi__icon op-kpi__icon--accent">
            <Users size={16} aria-hidden="true" />
          </span>
        </div>
        <div className="op-kpi__value">{formatNumber(kpis.passengers_today)}</div>
        <div className="op-kpi__hint">Walk-ups + app passes</div>
      </article>

      <article className="op-kpi">
        <div className="op-kpi__top">
          <span className="op-kpi__label">Passes sold today</span>
          <span className="op-kpi__icon">
            <Ticket size={16} aria-hidden="true" />
          </span>
        </div>
        <div className="op-kpi__value">{formatNumber(kpis.passes_sold_today)}</div>
        <div className="op-kpi__hint">Non-cancelled passes</div>
      </article>

      <article className="op-kpi">
        <div className="op-kpi__top">
          <span className="op-kpi__label">Credits redeemed</span>
          <span className="op-kpi__icon op-kpi__icon--amber">
            <Coins size={16} aria-hidden="true" />
          </span>
        </div>
        <div className="op-kpi__value">
          <span className="op-kpi__affix">≈ R</span>
          {formatNumber(kpis.credits_redeemed_today)}
        </div>
        <div className="op-kpi__hint">
          Top-ups today {formatRand(kpis.topups_today_credits)}
        </div>
      </article>

      <article className={`op-kpi ${alertsCount > 0 ? "op-kpi--alert" : ""}`.trim()}>
        <div className="op-kpi__top">
          <span className="op-kpi__label">Active alerts</span>
          <span className={`op-kpi__icon ${alertsCount > 0 ? "op-kpi__icon--amber" : ""}`.trim()}>
            <BellRing size={16} aria-hidden="true" />
          </span>
        </div>
        <div className="op-kpi__value">{formatNumber(alertsCount)}</div>
        <div className="op-kpi__hint">
          {alertsCount > 0 ? "Operator + driver alerts" : "All clear — none active"}
        </div>
      </article>

      <article className="op-kpi">
        <div className="op-kpi__top">
          <span className="op-kpi__label">On-time running</span>
          <span className="op-kpi__icon op-kpi__icon--accent">
            <Timer size={16} aria-hidden="true" />
          </span>
        </div>
        <div className="op-kpi__value">{formatNumber(kpis.on_time_percent)}%</div>
        <div className="op-kpi__meter" aria-hidden="true">
          <span className={`op-kpi__meter-fill is-${onTimeClass}`} style={{ width: `${onTime}%` }} />
        </div>
        <div className="op-kpi__hint">Seeded demo metric</div>
      </article>
    </section>
  );
}
