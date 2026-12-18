import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import {
  AlertCircle,
  BusFront,
  Check,
  CheckCircle2,
  Clock,
  CloudOff,
  Flag,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { Badge, Button, ErrorState, SegmentedControl, Skeleton } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import { usePolling } from "../../lib/hooks";
import { formatDateTime, formatRelative } from "../../lib/format";
import type { Operator, OperatorRoutePerf, Report } from "../../lib/types";
import OpModal from "./OpModal";
import { reportCategoryMeta, routeColorFor } from "./operatorMeta";

type ReportFilter = "open" | "resolved" | "all";
type Tone = "success" | "error";

export interface ReportsViewProps {
  operator: Operator;
  routes: Pick<OperatorRoutePerf, "route_id" | "color">[];
  now: number;
  notify: (message: string, tone?: Tone) => void;
  onAuthLost: (caught?: unknown) => void;
}

function ReportsSkeleton() {
  return (
    <div className="op-reports" role="status" aria-live="polite" aria-label="Loading rider reports">
      <span className="sr-only">Loading rider reports…</span>
      <div className="op-card" aria-hidden="true">
        <div className="op-skelcard__head">
          <div className="op-skelcard__lines">
            <Skeleton width={86} height={10} />
            <Skeleton width={170} height={20} />
            <Skeleton width={300} height={11} />
          </div>
          <Skeleton width={260} height={44} radius={999} />
        </div>
        <div className="op-reportlist op-reportlist--skeleton">
          {Array.from({ length: 2 }).map((_, index) => (
            <div key={index} className="op-report op-report--skeleton">
              <div className="op-report__top">
                <Skeleton width={38} height={38} radius={11} />
                <div className="op-skelcard__lines">
                  <Skeleton width={180} height={16} />
                  <Skeleton width={130} height={11} />
                </div>
              </div>
              <Skeleton width="88%" height={14} />
              <Skeleton width="62%" height={14} />
              <Skeleton width="52%" height={11} />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

const NOTE_MAX = 300;

/**
 * Rider reports inbox: open / resolved / all with counts, anonymous report
 * cards and a resolve dialog with an optional note (≤300 chars).
 */
export default function ReportsView({ operator, routes, now, notify, onAuthLost }: ReportsViewProps) {
  const { data, error, loading, refresh } = usePolling<{ reports: Report[] }>(() => api.getOperatorReports("all"), 5000);
  const reports = useMemo(() => data?.reports ?? [], [data]);

  const [filter, setFilter] = useState<ReportFilter>("open");
  const [resolving, setResolving] = useState<Report | null>(null);
  const [note, setNote] = useState("");
  const [noteError, setNoteError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const noteRef = useRef<HTMLTextAreaElement>(null);
  const uid = useId();

  const authFailed = Boolean(error && isAuthError(error as unknown as ApiError));
  useEffect(() => {
    if (error && isAuthError(error as unknown as ApiError)) onAuthLost(error);
  }, [error, onAuthLost]);

  const retry = useCallback(async () => {
    if (retrying) return;
    setRetrying(true);
    try {
      await refresh();
    } finally {
      setRetrying(false);
    }
  }, [refresh, retrying]);

  const openCount = reports.filter((report) => report.status === "open").length;
  const resolvedCount = reports.filter((report) => report.status === "resolved").length;
  const visible = useMemo(
    () => (filter === "all" ? reports : reports.filter((report) => report.status === filter)),
    [reports, filter]
  );

  function openResolve(report: Report) {
    setResolving(report);
    setNote("");
    setNoteError(null);
    setApiError(null);
  }

  function closeResolve() {
    if (submitting) return;
    setResolving(null);
    setNoteError(null);
    setApiError(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!resolving || submitting) return;
    const target = resolving;
    const cleanNote = note.trim();
    if (cleanNote.length > NOTE_MAX) {
      setNoteError(`Keep the note to ${NOTE_MAX} characters or fewer.`);
      noteRef.current?.focus();
      return;
    }
    setSubmitting(true);
    setNoteError(null);
    setApiError(null);
    try {
      await api.resolveReport(target.id, cleanNote || undefined);
      setResolving(null);
      notify(`Report ${target.reference} marked as resolved.`);
      await refresh();
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        onAuthLost(caught);
        return;
      }
      setApiError(
        caught instanceof ApiError ? caught.message : "We couldn't resolve that report. Check your connection and try again."
      );
      void refresh();
    } finally {
      setSubmitting(false);
    }
  }

  if (!data) {
    if (loading || authFailed) return <ReportsSkeleton />;
    return (
      <section className="op-card">
        <ErrorState
          title="We couldn't load rider reports"
          message={error?.message || "The reports inbox is unavailable right now. Check the connection and try again."}
          onRetry={() => void retry()}
        />
      </section>
    );
  }

  const emptyCopy =
    filter === "open"
      ? {
          title: "No open reports — nice and quiet.",
          desc: `When a rider reports a concern on one of ${operator.short_name}'s buses, it lands here for you to review. Seeded demo reports are included.`,
        }
      : filter === "resolved"
        ? {
            title: "No resolved reports yet.",
            desc: "Reports you mark as resolved are kept here together with your resolution note.",
          }
        : {
            title: "No reports yet.",
            desc: `Reports from riders on ${operator.short_name}'s buses will appear here. Rider identities are never shared.`,
          };

  return (
    <div className="op-reports">
      <section className="op-card op-reports-card" aria-labelledby="op-reports-title">
        <header className="op-card__head op-reports__head">
          <div>
            <div className="op-card__eyebrow">Rider feedback</div>
            <h2 className="op-card__title" id="op-reports-title">
              Reports inbox
            </h2>
            <p className="op-card__sub">
              Concerns raised by riders on your buses. We never share a rider's name, number or device — only what you need
              to follow up.
            </p>
          </div>
          <div className="op-reports__filter">
            <SegmentedControl<ReportFilter>
              options={[
                { value: "open", label: `Open · ${openCount}` },
                { value: "resolved", label: `Resolved · ${resolvedCount}` },
                { value: "all", label: `All · ${reports.length}` },
              ]}
              value={filter}
              onChange={setFilter}
              ariaLabel="Filter rider reports by status"
            />
          </div>
        </header>

        {error && !authFailed && (
          <div className="op-inlinewarn" role="status">
            <CloudOff size={15} aria-hidden="true" />
            <span>Live report updates are paused — showing the last loaded reports.</span>
            <button type="button" className="op-linkbtn" onClick={() => void retry()} disabled={retrying}>
              {retrying ? "Retrying…" : "Retry"}
            </button>
          </div>
        )}

        {visible.length === 0 ? (
          <div className="op-empty">
            <span className={`op-empty__icon ${filter === "open" ? "op-empty__icon--ok" : ""}`.trim()} aria-hidden="true">
              {filter === "open" ? <CheckCircle2 size={24} /> : <Flag size={24} />}
            </span>
            <div>
              <div className="op-empty__title">{emptyCopy.title}</div>
              <div className="op-empty__desc">{emptyCopy.desc}</div>
            </div>
          </div>
        ) : (
          <ul className="op-reportlist">
            {visible.map((report) => {
              const category = reportCategoryMeta(report.category);
              const isOpen = report.status === "open";
              const color = routeColorFor(report.route_id, routes);
              const titleId = `op-report-${report.id}`;
              return (
                <li key={report.id}>
                  <article
                    className={`op-report ${isOpen ? "op-report--open" : "op-report--resolved"}`}
                    aria-labelledby={titleId}
                  >
                    <div className="op-report__top">
                      <span className={`op-report__icon op-report__icon--${category.tone}`} aria-hidden="true">
                        {category.icon}
                      </span>
                      <div className="op-report__heading">
                        <div className="op-report__titlerow">
                          <h3 className="op-report__cat" id={titleId}>
                            {category.label}
                          </h3>
                          <span className="op-report__ref mono">{report.reference}</span>
                          <Badge tone={isOpen ? "amber" : "green"} dot>
                            {isOpen ? "Open" : "Resolved"}
                          </Badge>
                        </div>
                        <div className="op-report__when">
                          <Clock size={12} aria-hidden="true" />
                          <span title={formatDateTime(report.created_at)}>
                            {formatRelative(report.created_at, now)} <span aria-hidden="true">·</span>{" "}
                            {formatDateTime(report.created_at)}
                          </span>
                        </div>
                      </div>
                      {isOpen && (
                        <div className="op-report__action">
                          <Button
                            type="button"
                            variant="primary"
                            size="sm"
                            icon={<Check size={14} aria-hidden="true" />}
                            onClick={() => openResolve(report)}
                            aria-label={`Resolve report ${report.reference}: ${category.label}`}
                          >
                            Resolve
                          </Button>
                        </div>
                      )}
                    </div>

                    <blockquote className="op-report__msg">{report.message}</blockquote>

                    <div className="op-report__meta">
                      <span className="op-report__meta-item">
                        <UserRound size={13} aria-hidden="true" />
                        {report.driver_name ?? "Driver not recorded"}
                      </span>
                      {report.route_code && (
                        <span className="op-routechip" title={report.route_name ?? undefined}>
                          <span
                            className="op-routechip__dot"
                            style={{ background: color ?? "var(--ink-3)" }}
                            aria-hidden="true"
                          />
                          {report.route_code}
                        </span>
                      )}
                      {report.bus_label && (
                        <span className="op-report__meta-item">
                          <BusFront size={13} aria-hidden="true" />
                          {report.bus_label}
                        </span>
                      )}
                      {report.route_name && <span className="op-report__metamuted">{report.route_name}</span>}
                      <span className="op-report__anon">
                        <ShieldCheck size={13} aria-hidden="true" />
                        Rider report · identity not shared
                      </span>
                    </div>

                    {!isOpen && (
                      <div className="op-report__resolution">
                        <div className="op-report__resolution-head">
                          <CheckCircle2 size={15} aria-hidden="true" />
                          <span>
                            Resolved{" "}
                            {report.resolved_at
                              ? `${formatDateTime(report.resolved_at)} · ${formatRelative(report.resolved_at, now)}`
                              : "—"}
                          </span>
                        </div>
                        {report.resolution_note ? (
                          <p className="op-report__note">“{report.resolution_note}”</p>
                        ) : (
                          <p className="op-report__note op-report__note--empty">No resolution note was added.</p>
                        )}
                      </div>
                    )}
                  </article>
                </li>
              );
            })}
          </ul>
        )}

        <p className="op-reports__note">
          <strong>Demo data:</strong> seeded demo reports are included. Reports come from riders on your buses; rider
          identities are never shared with operators or the platform owner.
        </p>
      </section>

      {resolving && (
        <OpModal
          open
          title="Resolve rider report"
          subtitle={`${resolving.reference} · ${reportCategoryMeta(resolving.category).label}`}
          icon={<CheckCircle2 size={18} />}
          busy={submitting}
          onClose={closeResolve}
        >
          <form className="op-driverform" onSubmit={handleSubmit} noValidate aria-busy={submitting || undefined}>
            <div className="op-report__summary">
              <div className="op-report__summarymeta">
                <span className="op-report__meta-item">
                  <UserRound size={13} aria-hidden="true" />
                  {resolving.driver_name ?? "Driver not recorded"}
                </span>
                {resolving.route_code && (
                  <span className="op-routechip">
                    <span
                      className="op-routechip__dot"
                      style={{ background: routeColorFor(resolving.route_id, routes) ?? "var(--ink-3)" }}
                      aria-hidden="true"
                    />
                    {resolving.route_code}
                  </span>
                )}
                {resolving.bus_label && (
                  <span className="op-report__meta-item">
                    <BusFront size={13} aria-hidden="true" />
                    {resolving.bus_label}
                  </span>
                )}
              </div>
              <p className="op-report__summarymsg">{resolving.message}</p>
            </div>

            <div className="op-field">
              <div className="op-field__labelrow">
                <label className="label" htmlFor={`${uid}-note`}>
                  Resolution note <span className="op-optional">(optional)</span>
                </label>
                <span className={`op-counter mono ${note.length >= NOTE_MAX ? "is-limit" : ""}`.trim()} aria-hidden="true">
                  {note.length}/{NOTE_MAX}
                </span>
              </div>
              <textarea
                id={`${uid}-note`}
                ref={noteRef}
                data-autofocus
                className="input op-textarea"
                rows={3}
                value={note}
                maxLength={NOTE_MAX}
                placeholder="e.g. Spoke to the driver and reminded the team about customer-care standards."
                disabled={submitting}
                onChange={(event) => {
                  setNote(event.target.value);
                  if (noteError) setNoteError(null);
                  if (apiError) setApiError(null);
                }}
                aria-invalid={noteError ? true : undefined}
                aria-describedby={`${uid}-note-hint${noteError ? ` ${uid}-note-error` : ""}`}
              />
              <p className="op-field__hint" id={`${uid}-note-hint`}>
                A short record for your team, shown on the resolved report. Riders don't receive replies in this pilot.
              </p>
              {noteError && (
                <p className="op-field__error" id={`${uid}-note-error`}>
                  <AlertCircle size={13} aria-hidden="true" /> {noteError}
                </p>
              )}
            </div>

            {apiError && (
              <div className="op-formerror" role="alert">
                <AlertCircle size={16} aria-hidden="true" />
                <div>
                  <strong>Couldn't resolve the report.</strong>
                  <span>{apiError}</span>
                </div>
              </div>
            )}

            <div className="op-compose__actions">
              <Button variant="secondary" onClick={closeResolve} disabled={submitting}>
                Cancel
              </Button>
              <Button
                type="submit"
                variant="primary"
                loading={submitting}
                icon={<CheckCircle2 size={15} aria-hidden="true" />}
              >
                {submitting ? "Resolving…" : "Mark as resolved"}
              </Button>
            </div>
            <p className="op-compose__foot">
              Resolving moves this report to Resolved and keeps it on record for your team. It cannot be reopened from this
              view.
            </p>
          </form>
        </OpModal>
      )}
    </div>
  );
}
