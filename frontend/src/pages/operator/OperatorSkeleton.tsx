import { Skeleton } from "../../components/ui";

const BAR_HEIGHTS = [18, 44, 96, 62, 26, 22, 18, 22, 18, 22, 34, 58, 72, 40, 20, 14, 10, 8];

/** First-load placeholder that mirrors the Overview layout so nothing jumps. */
export default function OperatorSkeleton() {
  return (
    <div className="op-skeleton" role="status" aria-live="polite" aria-label="Loading operator dashboard">
      <span className="sr-only">Loading operator dashboard…</span>

      <div className="op-kpis" aria-hidden="true">
        {Array.from({ length: 6 }).map((_, index) => (
          <div key={index} className={`op-kpi op-kpi--skeleton ${index === 0 ? "op-kpi--skeleton-hero" : ""}`.trim()}>
            <Skeleton width={index === 0 ? 92 : 84} height={11} />
            <Skeleton width={index % 3 === 0 ? 88 : 64} height={30} />
            <Skeleton width={index % 2 === 0 ? 110 : 92} height={10} />
          </div>
        ))}
      </div>

      <div className="op-dash" aria-hidden="true">
        <div className="op-dash__main">
          <div className="op-card op-skelcard">
            <div className="op-skelcard__head">
              <div className="op-skelcard__lines">
                <Skeleton width={80} height={10} />
                <Skeleton width={168} height={20} />
                <Skeleton width={240} height={11} />
              </div>
              <Skeleton width={128} height={38} radius={14} />
            </div>
            <div className="op-skelchart">
              {BAR_HEIGHTS.map((height, index) => (
                <Skeleton key={index} width="100%" height={`${height}%`} radius={7} />
              ))}
            </div>
          </div>

          <div className="op-card op-skelcard">
            <div className="op-skelcard__lines">
              <Skeleton width={72} height={10} />
              <Skeleton width={160} height={20} />
            </div>
            <div className="op-skelrows">
              {Array.from({ length: 3 }).map((_, index) => (
                <div key={index} className="op-skelrow">
                  <Skeleton width={46} height={28} radius={9} />
                  <Skeleton width="32%" height={14} />
                  <Skeleton width={54} height={14} />
                  <Skeleton width={68} height={14} />
                  <Skeleton width="18%" height={10} />
                </div>
              ))}
            </div>
          </div>

          <div className="op-card op-skelcard">
            <div className="op-skelcard__lines">
              <Skeleton width={88} height={10} />
              <Skeleton width={140} height={20} />
            </div>
            <div className="op-skelrows">
              {Array.from({ length: 4 }).map((_, index) => (
                <div key={index} className="op-skelrow">
                  <Skeleton width={36} height={36} radius={11} />
                  <Skeleton width="34%" height={14} />
                  <Skeleton width={62} height={14} />
                  <Skeleton width="22%" height={14} />
                  <Skeleton width="24%" height={10} />
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="op-dash__side">
          <div className="op-card op-skelcard">
            <div className="op-skelcard__lines">
              <Skeleton width={96} height={10} />
              <Skeleton width={128} height={20} />
            </div>
            <Skeleton width="100%" height={112} radius={14} />
            <Skeleton width="100%" height={112} radius={14} />
          </div>
          <div className="op-card op-skelcard">
            <div className="op-skelcard__lines">
              <Skeleton width={72} height={10} />
              <Skeleton width={132} height={20} />
            </div>
            <div className="op-skelrows">
              {Array.from({ length: 5 }).map((_, index) => (
                <div key={index} className="op-skelrow op-skelrow--feed">
                  <Skeleton width={30} height={30} radius={9} />
                  <Skeleton width={index % 2 === 0 ? "66%" : "52%"} height={13} />
                  <Skeleton width={42} height={10} />
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
