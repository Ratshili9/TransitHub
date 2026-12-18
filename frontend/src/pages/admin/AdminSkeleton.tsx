import { Skeleton } from "../../components/ui";

/**
 * First-load skeleton for the owner console. Mirrors the overview layout so the
 * page settles without a big reflow once the first /admin/overview lands.
 */
export default function AdminSkeleton() {
  return (
    <div className="admin-view admin-skeleton">
      <span className="sr-only" role="status" aria-live="polite">
        Loading the owner console…
      </span>
      <div aria-hidden="true">
        <div className="admin-skeleton__brief">
          <div className="stack-sm">
            <Skeleton width={110} height={12} radius={99} />
            <Skeleton width="42%" height={30} radius={10} />
            <Skeleton width="64%" height={14} />
          </div>
          <div className="admin-skeleton__brief-actions">
            <Skeleton width={158} height={46} radius={99} />
            <Skeleton width={106} height={46} radius={99} />
            <Skeleton width={150} height={46} radius={99} />
          </div>
        </div>

        <div className="admin-kpis">
          {Array.from({ length: 8 }).map((_, index) => (
            <div className="admin-kpi admin-skeleton__kpi" key={index}>
              <Skeleton width={38} height={38} radius={12} />
              <Skeleton width="48%" height={11} />
              <Skeleton width="36%" height={30} radius={8} />
              <Skeleton width="72%" height={11} />
            </div>
          ))}
        </div>

        <div className="admin-panel admin-skeleton__panel">
          <div className="between" style={{ marginBottom: 16 }}>
            <div className="stack-sm">
              <Skeleton width={150} height={20} />
              <Skeleton width={240} height={12} />
            </div>
            <Skeleton width={150} height={44} radius={99} />
          </div>
          {Array.from({ length: 3 }).map((_, index) => (
            <div className="admin-skeleton__row" key={index}>
              <Skeleton width={40} height={40} radius={12} />
              <div className="grow stack-sm">
                <Skeleton width="34%" height={15} />
                <Skeleton width="22%" height={11} />
              </div>
              <Skeleton width={74} height={24} radius={99} />
              <Skeleton width={44} height={14} />
              <Skeleton width={44} height={14} />
              <Skeleton width={44} height={14} />
              <Skeleton width={44} height={14} />
            </div>
          ))}
        </div>

        <div className="admin-grid-2">
          <div className="admin-panel admin-skeleton__panel">
            <Skeleton width={140} height={20} />
            {Array.from({ length: 3 }).map((_, index) => (
              <div className="admin-skeleton__report" key={index}>
                <div className="row">
                  <Skeleton width={32} height={32} radius={10} />
                  <Skeleton width={130} height={14} />
                  <Skeleton width={62} height={22} radius={99} />
                </div>
                <Skeleton width="92%" height={13} />
                <Skeleton width="58%" height={11} />
              </div>
            ))}
          </div>
          <div className="stack">
            <div className="admin-panel admin-skeleton__panel">
              <Skeleton width={100} height={20} />
              <Skeleton width="100%" height={12} radius={99} />
              <div className="row wrap">
                {Array.from({ length: 6 }).map((_, index) => (
                  <Skeleton key={index} width={index % 2 ? 92 : 76} height={26} radius={99} />
                ))}
              </div>
            </div>
            <div className="admin-panel admin-skeleton__panel">
              <Skeleton width={120} height={20} />
              {Array.from({ length: 2 }).map((_, index) => (
                <div className="admin-skeleton__report" key={index}>
                  <div className="row">
                    <Skeleton width={32} height={32} radius={10} />
                    <Skeleton width={160} height={14} />
                  </div>
                  <Skeleton width="86%" height={12} />
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
