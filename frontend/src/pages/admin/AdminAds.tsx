import {
  ArrowUpRight,
  CalendarClock,
  CircleAlert,
  Megaphone,
  MousePointerClick,
  Pause,
  Play,
  Plus,
  Sparkles,
  Trash2,
} from "lucide-react";
import { Button, EmptyState, ErrorState, Skeleton } from "../../components/ui";
import type { Ad } from "../../lib/types";
import { formatNumber } from "../../lib/format";
import {
  adScheduleLabel,
  adStatusInfo,
  adSummaryCounts,
  countLabel,
  initialsOf,
} from "./adminMeta";
import { AdStatusBadge, AdminDemoNote } from "./adminUi";

export interface AdminAdsProps {
  ads: Ad[] | null;
  loading: boolean;
  error: string | null;
  now: number;
  busyAdId: string | null;
  onNewAd: () => void;
  onRetry: () => void;
  onToggleStatus: (ad: Ad) => void;
  onDelete: (ad: Ad) => void;
}

/**
 * Ads: Sponsored cards shown on passenger Home. Cards mirror the rider-facing
 * creative, with schedule, clicks and pause/activate/delete controls.
 */
export default function AdminAds({
  ads,
  loading,
  error,
  now,
  busyAdId,
  onNewAd,
  onRetry,
  onToggleStatus,
  onDelete,
}: AdminAdsProps) {
  const list = ads ?? [];
  const summary = adSummaryCounts(list, now);
  const firstLoad = ads === null && loading;

  return (
    <div className="admin-view admin-ads">
      <div className="admin-toolbar">
        <p className="admin-intro">
          Ads appear in the <strong>Sponsored</strong> section on the passenger Home screen. Pause or delete them any
          time — riders only see cards that are active and in schedule.
        </p>
        <Button variant="primary" icon={<Plus size={17} aria-hidden="true" />} onClick={onNewAd}>
          New ad
        </Button>
      </div>

      {!firstLoad && ads !== null && (
        <section className="admin-summary admin-summary--5" aria-label="Ad summary">
          <div className="admin-summary__cell">
            <span className="admin-summary__icon admin-summary__icon--green" aria-hidden="true">
              <Megaphone size={17} />
            </span>
            <div>
              <span className="admin-summary__label">Active</span>
              <span className="admin-summary__value">{formatNumber(summary.active)}</span>
              <span className="admin-summary__hint">Live on Home now</span>
            </div>
          </div>
          <div className="admin-summary__cell">
            <span className="admin-summary__icon admin-summary__icon--amber" aria-hidden="true">
              <Pause size={17} />
            </span>
            <div>
              <span className="admin-summary__label">Paused</span>
              <span className="admin-summary__value">{formatNumber(summary.paused)}</span>
              <span className="admin-summary__hint">Hidden from riders</span>
            </div>
          </div>
          <div className="admin-summary__cell">
            <span className="admin-summary__icon admin-summary__icon--blue" aria-hidden="true">
              <CalendarClock size={17} />
            </span>
            <div>
              <span className="admin-summary__label">Scheduled</span>
              <span className="admin-summary__value">{formatNumber(summary.scheduled)}</span>
              <span className="admin-summary__hint">Starts later</span>
            </div>
          </div>
          <div className="admin-summary__cell">
            <span className="admin-summary__icon admin-summary__icon--neutral" aria-hidden="true">
              <CircleAlert size={17} />
            </span>
            <div>
              <span className="admin-summary__label">Ended</span>
              <span className="admin-summary__value">{formatNumber(summary.ended)}</span>
              <span className="admin-summary__hint">Past their end date</span>
            </div>
          </div>
          <div className="admin-summary__cell">
            <span className="admin-summary__icon admin-summary__icon--violet" aria-hidden="true">
              <MousePointerClick size={17} />
            </span>
            <div>
              <span className="admin-summary__label">Total clicks</span>
              <span className="admin-summary__value">{formatNumber(summary.clicks)}</span>
              <span className="admin-summary__hint">Across all ads</span>
            </div>
          </div>
        </section>
      )}

      {firstLoad ? (
        <div className="admin-adgrid" role="status" aria-live="polite">
          <span className="sr-only">Loading ads…</span>
          {Array.from({ length: 2 }).map((_, index) => (
            <div className="admin-adcard admin-adcard--skeleton" key={index} aria-hidden="true">
              <div className="row">
                <Skeleton width={42} height={42} radius={12} />
                <div className="grow stack-sm">
                  <Skeleton width="42%" height={15} />
                  <Skeleton width="28%" height={11} />
                </div>
                <Skeleton width={68} height={24} radius={99} />
              </div>
              <Skeleton width="100%" height={146} radius={16} />
              <div className="row">
                <Skeleton width={140} height={13} />
                <Skeleton width={70} height={13} />
              </div>
              <div className="row">
                <Skeleton width={90} height={44} radius={99} />
                <Skeleton width={84} height={44} radius={99} />
              </div>
            </div>
          ))}
        </div>
      ) : ads === null ? (
        <section className="admin-panel">
          <ErrorState
            title="We couldn't load the ads"
            message={error || "The ad list is unavailable right now. Check the connection and try again."}
            onRetry={onRetry}
          />
        </section>
      ) : list.length === 0 ? (
        <section className="admin-panel">
          <EmptyState
            icon={<Megaphone size={24} />}
            title="No ads yet"
            description="Create a Sponsored card to show on passenger Home. Always labelled “Sponsored · Demo sponsor”."
            action={
              <Button variant="primary" icon={<Plus size={16} aria-hidden="true" />} onClick={onNewAd}>
                New ad
              </Button>
            }
          />
        </section>
      ) : (
        <>
          {error && (
            <div className="admin-inlineerr" role="status">
              <CircleAlert size={15} aria-hidden="true" />
              <span>Couldn&apos;t refresh the ad list — showing the last update. {error}</span>
            </div>
          )}
          <ul className="admin-adgrid">
            {list.map((ad) => {
              const status = adStatusInfo(ad, now);
              const ended = status.key === "ended";
              const paused = ad.status === "paused";
              const busy = busyAdId === ad.id;
              const schedule = adScheduleLabel(ad);
              return (
                <li key={ad.id}>
                  <article
                    className={`admin-adcard ${status.key === "paused" || ended ? "is-muted" : ""}`.trim()}
                    aria-labelledby={`ad-${ad.id}-title`}
                  >
                    <header className="admin-adcard__head">
                      <div className="admin-adcard__adv">
                        <span className="admin-adcard__mark" aria-hidden="true">
                          {initialsOf(ad.advertiser)}
                        </span>
                        <div className="admin-adcard__advtext">
                          <span className="admin-adcard__name">{ad.advertiser}</span>
                          <span className="admin-adcard__place">Home banner · Sponsored</span>
                        </div>
                      </div>
                      <AdStatusBadge ad={ad} now={now} showDetail />
                    </header>

                    <div className="admin-adcard__creative">
                      <span className="admin-adcard__sponsored">
                        <Sparkles size={12} aria-hidden="true" /> Sponsored · Demo sponsor
                      </span>
                      <h3 className="admin-adcard__title" id={`ad-${ad.id}-title`}>
                        {ad.title}
                      </h3>
                      <p className="admin-adcard__body">{ad.body}</p>
                      <div className="admin-adcard__ctaline">
                        <span className="admin-adcard__cta">
                          {ad.cta_label}
                          <ArrowUpRight size={13} aria-hidden="true" />
                        </span>
                        <span className="admin-adcard__url mono" title={ad.cta_url}>
                          {ad.cta_url}
                        </span>
                      </div>
                    </div>

                    <dl className="admin-adcard__meta">
                      <div>
                        <dt>
                          <CalendarClock size={13} aria-hidden="true" /> Schedule
                        </dt>
                        <dd>{schedule}</dd>
                      </div>
                      <div>
                        <dt>
                          <MousePointerClick size={13} aria-hidden="true" /> Clicks
                        </dt>
                        <dd>{formatNumber(ad.click_count)}</dd>
                      </div>
                    </dl>

                    <footer className="admin-adcard__foot">
                      <span className="admin-adcard__id mono" title="Ad ID">
                        {ad.id}
                      </span>
                      <div className="admin-adcard__actions">
                        <Button
                          variant={paused ? "primary" : "secondary"}
                          size="sm"
                          icon={
                            paused ? (
                              <Play size={14} aria-hidden="true" />
                            ) : (
                              <Pause size={14} aria-hidden="true" />
                            )
                          }
                          onClick={() => onToggleStatus(ad)}
                          loading={busy}
                          disabled={ended}
                          title={ended ? "This ad has ended — its end date is in the past." : undefined}
                          aria-label={
                            paused
                              ? `Activate ad: ${ad.title}${ended ? " (ended — disabled)" : ""}`
                              : `Pause ad: ${ad.title}`
                          }
                        >
                          {paused ? "Activate" : "Pause"}
                        </Button>
                        <Button
                          variant="danger-soft"
                          size="sm"
                          icon={<Trash2 size={14} aria-hidden="true" />}
                          onClick={() => onDelete(ad)}
                          aria-label={`Delete ad: ${ad.title}`}
                        >
                          Delete
                        </Button>
                      </div>
                    </footer>
                  </article>
                </li>
              );
            })}
          </ul>
          <AdminDemoNote>
            {countLabel(list.length, "ad")} on the platform. Click counts come from the public “Sponsored” cards on
            passenger Home. Advertisers, offers and clicks are fictional demo data.
          </AdminDemoNote>
        </>
      )}
    </div>
  );
}
