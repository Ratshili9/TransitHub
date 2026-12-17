import { useMemo, useState } from "react";
import { formatNumber } from "../../lib/format";

export interface HourlyDatum {
  hour: string;
  boardings: number;
}

/** Pick a human-friendly y-axis: clean integer steps, 3–5 gridlines, max >= data max. */
function niceScale(rawMax: number, divisions = 4): { max: number; ticks: number[] } {
  const safe = Math.max(rawMax, 1);
  const rough = safe / divisions;
  const magnitude = Math.pow(10, Math.floor(Math.log10(rough)));
  const normalized = rough / magnitude;
  const step = (normalized <= 1 ? 1 : normalized <= 2 ? 2 : normalized <= 5 ? 5 : 10) * magnitude;
  const max = Math.ceil(safe / step) * step;
  const count = Math.max(1, Math.round(max / step));
  const ticks: number[] = [];
  for (let i = count; i >= 0; i -= 1) ticks.push(i * step);
  return { max, ticks };
}

function tickLabel(value: number): string {
  return Number.isInteger(value) ? formatNumber(value) : value.toFixed(1);
}

/**
 * Boardings-by-hour chart — pure HTML/CSS bars over an SVG-free grid so the type
 * stays crisp and the chart scales with the card. Hover/focus detail is a bonus;
 * a visually-hidden data table is the accessible equivalent.
 */
export default function HourlyChart({ data }: { data: HourlyDatum[] }) {
  const [hover, setHover] = useState<number | null>(null);

  const model = useMemo(() => {
    const rows = data.length > 0 ? data : [];
    const total = rows.reduce((sum, row) => sum + row.boardings, 0);
    const maxRaw = rows.reduce((best, row) => Math.max(best, row.boardings), 0);
    const peakIndex = rows.reduce((best, row, index) => (row.boardings > rows[best].boardings ? index : best), 0);
    const peak = rows[peakIndex];
    const { max, ticks } = niceScale(maxRaw);
    return { rows, total, max, ticks, peakIndex, peak, hasPeak: Boolean(peak && peak.boardings > 0) };
  }, [data]);

  const { rows, total, max, ticks, peakIndex, peak, hasPeak } = model;

  if (rows.length === 0) {
    return (
      <section className="op-card op-chart-card" aria-labelledby="op-chart-title">
        <header className="op-card__head">
          <div>
            <div className="op-card__eyebrow">Demand curve</div>
            <h2 className="op-card__title" id="op-chart-title">
              Boardings by hour
            </h2>
          </div>
        </header>
        <p className="op-chart__empty">No boarding data has been recorded for today yet.</p>
      </section>
    );
  }

  const peakText = hasPeak ? `${formatNumber(peak.boardings)} boardings at ${peak.hour}:00` : "no boardings yet";
  const ariaLabel = `Bar chart of passenger boardings by hour, 05:00 to 22:00 South African time. Total ${formatNumber(total)} boardings today; peak ${peakText}.`;

  return (
    <section className="op-card op-chart-card" aria-labelledby="op-chart-title">
      <header className="op-card__head op-chart-card__head">
        <div className="op-chart-card__heading">
          <div className="op-card__eyebrow">Demand curve</div>
          <h2 className="op-card__title" id="op-chart-title">
            Boardings by hour
          </h2>
          <p className="op-card__sub">Boardings across the network today · 05:00–22:00 SAST</p>
        </div>
        <div className="op-chart__stats">
          <div className="op-chart__stat">
            <span>Total today</span>
            <strong className="mono">{formatNumber(total)}</strong>
          </div>
          <span className="op-chart__statdiv" aria-hidden="true" />
          <div className="op-chart__stat">
            <span>Peak hour</span>
            <strong>
              {hasPeak ? (
                <>
                  {peak.hour}:00 <em className="mono">· {formatNumber(peak.boardings)}</em>
                </>
              ) : (
                "—"
              )}
            </strong>
          </div>
        </div>
      </header>

      <div className="op-chart" role="img" aria-label={ariaLabel}>
        <div className="op-chart__y" aria-hidden="true">
          {ticks.map((tick) => (
            <span key={tick} className="op-chart__ytick" style={{ bottom: `${(tick / max) * 100}%` }}>
              {tickLabel(tick)}
            </span>
          ))}
        </div>

        <div className="op-chart__plot">
          <div className="op-chart__grid" aria-hidden="true">
            {ticks.map((tick) => (
              <span
                key={tick}
                className={`op-chart__gridline ${tick === 0 ? "is-base" : ""}`.trim()}
                style={{ bottom: `${(tick / max) * 100}%` }}
              />
            ))}
          </div>

          <div className="op-chart__bars">
            {rows.map((row, index) => {
              const heightPct = max > 0 ? (row.boardings / max) * 100 : 0;
              const isPeak = hasPeak && index === peakIndex;
              const isZero = row.boardings <= 0;
              const isActive = hover === index;
              const edgeClass = index === 0 ? " is-edge-left" : index === rows.length - 1 ? " is-edge-right" : "";
              return (
                <div
                  key={row.hour}
                  className={`op-chart__col ${isActive ? "is-hover" : ""}`.trim()}
                  onMouseEnter={() => setHover(index)}
                  onMouseLeave={() => setHover((current) => (current === index ? null : current))}
                >
                  {isActive && (
                    <div
                      className={`op-chart__tip${edgeClass}`}
                      style={{ bottom: `calc(${Math.max(heightPct, 2)}% + 8px)` }}
                      aria-hidden="true"
                    >
                      <strong>{row.hour}:00</strong>
                      <span>{formatNumber(row.boardings)} boardings</span>
                      {isPeak && <em>Peak</em>}
                    </div>
                  )}
                  <div
                    className={`op-chart__bar ${isPeak ? "is-peak" : ""} ${isZero ? "is-zero" : ""}`.trim()}
                    style={{ height: `${isZero ? 2 : Math.max(heightPct, 2.5)}%` }}
                    title={`${row.hour}:00 — ${formatNumber(row.boardings)} boardings${isPeak ? " (peak hour)" : ""}`}
                    aria-hidden="true"
                  />
                </div>
              );
            })}
          </div>

          <div className="op-chart__xlabels" aria-hidden="true">
            {rows.map((row, index) => (
              <span
                key={row.hour}
                className={index % 3 === 0 || index === rows.length - 1 ? "" : "is-quiet"}
              >
                {row.hour}
              </span>
            ))}
          </div>
        </div>
      </div>

      <footer className="op-chart__foot">
        <div className="op-chart__legend">
          <span className="op-chart__key op-chart__key--accent">
            <i aria-hidden="true" /> Boardings
          </span>
          <span className="op-chart__key op-chart__key--peak">
            <i aria-hidden="true" /> Peak hour
          </span>
        </div>
        <span className="op-chart__note">
          {hasPeak ? `Peak ${formatNumber(peak.boardings)} at ${peak.hour}:00 · ` : ""}
          Demo boarding log · SAST
        </span>
      </footer>

      <table className="sr-only">
        <caption>Passenger boardings by hour of day (SAST), today</caption>
        <thead>
          <tr>
            <th scope="col">Hour</th>
            <th scope="col">Boardings</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.hour}>
              <th scope="row">{row.hour}:00</th>
              <td>{row.boardings}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
