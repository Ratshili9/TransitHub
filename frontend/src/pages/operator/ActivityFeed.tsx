import { formatRelative, formatTime } from "../../lib/format";
import type { OperatorActivity } from "../../lib/types";
import { activityMeta } from "./operatorMeta";

/** Recent activity timeline — passes, top-ups, boardings and alerts from today. */
export default function ActivityFeed({ items, now }: { items: OperatorActivity[]; now: number }) {
  return (
    <section className="op-card op-activity" aria-labelledby="op-activity-title">
      <header className="op-card__head">
        <div>
          <div className="op-card__eyebrow">Today</div>
          <h2 className="op-card__title" id="op-activity-title">
            Recent activity
          </h2>
          <p className="op-card__sub">Latest pass sales, top-ups, boardings and alerts.</p>
        </div>
      </header>

      {items.length === 0 ? (
        <p className="op-card__empty">
          Nothing has happened yet today — pass sales, top-ups, boardings and alerts will appear here.
        </p>
      ) : (
        <ol className="op-feed">
          {items.map((item) => {
            const meta = activityMeta(item.kind);
            return (
              <li key={item.id} className="op-feed__item">
                <span
                  className={`op-feed__icon op-feed__icon--${meta.tone}`}
                  aria-hidden="true"
                  title={meta.label}
                >
                  {meta.icon}
                </span>
                <span className="op-feed__text">{item.text}</span>
                <time className="op-feed__time" dateTime={item.at} title={formatTime(item.at)}>
                  {formatRelative(item.at, now)}
                </time>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
