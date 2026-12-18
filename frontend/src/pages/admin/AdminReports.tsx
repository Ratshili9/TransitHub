import { useMemo, useState } from "react";
import {
  BusFront,
  Building2,
  CheckCircle2,
  CircleAlert,
  Flag,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { Button, EmptyState, ErrorState, SegmentedControl, Skeleton } from "../../components/ui";
import type { Report } from "../../lib/types";
import { formatDateTime, formatRelative } from "../../lib/format";
import { filterReports, type ReportFilter } from "./adminMeta";
import {
  AdminDemoNote,
  ReportCategoryChip,
  ReportStatusBadge,
  categoryIcon,
} from "./adminUi";

export interface AdminReportsProps {
  reports: Report[] | null;
  loading: boolean;
  error: string | null;
  now: number;
  onRetry: () => void;
  onResolve: (report: Report) => void;
}

/**
 * Reports: every rider concern across operators, filterable by status with
 * counts. Resolving opens a note dialog (see AdminResolveModal in Workspace).
 */
export default function AdminReports({ reports, loading, error, now, onRetry, onResolve }: AdminReportsProps) {
  const [filter, setFilter] = useState<ReportFilter>("open");

  const sorted = useMemo(() => {
    if (!reports) return [];
    return [...reports].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  }, [reports]);

  const openCount = sorted.filter((report) => report.status === "open").length;
  const resolvedCount = sorted.filter((report) => report.status === "resolved").length;
  const total = sorted.length;
  const filtered = useMemo(() => filterReports(sorted, filter), [sorted, filter]);
  const firstLoad = reports === null && loading;

  const filterOptions: { value: ReportFilter; label: string }[] = [
    { value: "open", label: reports === null ? "Open" : `Open · ${openCount}` },
    { value: "resolved", label: reports === null ? "Resolved" : `Resolved · ${resolvedCount}` },
    { value: "all", label: reports === null ? "All" : `All · ${total}` },
  ];

  const emptyCopy =
    filter === "open"
      ? {
          icon: openCount === 0 && total > 0 ? <CheckCircle2 size={24} /> : <Flag size={24} />,
          title: total === 0 ? "No reports yet" : "No open reports — nice and quiet.",
          description:
            total === 0
              ? "When a rider reports a concern on a bus, it will land here for review."
              : "Everything has been resolved. Seeded demo reports are included, so the list won't be empty for long.",
        }
      : filter === "resolved"
        ? {
            icon: <CheckCircle2 size={24} />,
            title: "No resolved reports yet",
            description: "Resolve an open report and it will move here with its resolution note.",
          }
        : {
            icon: <Flag size={24} />,
            title: "No reports yet",
            description: "When a rider reports a concern on a bus, it will land here for review.",
          };

  return (
    <div className="admin-view admin-reports">
      {firstLoad ? (
        <div className="admin-reportlist" role="status" aria-live="polite">
          <span className="sr-only">Loading rider reports…</span>
          {Array.from({ length: 3 }).map((_, index) => (
            <div className="admin-panel admin-reportcard admin-reportcard--skeleton" key={index} aria-hidden="true">
              <div className="row">
                <Skeleton width={38} height={38} radius={11} />
                <div className="grow stack-sm">
                  <Skeleton width="32%" height={15} />
                  <Skeleton width="24%" height={11} />
                </div>
                <Skeleton width={74} height={24} radius={99} />
              </div>
              <Skeleton width="94%" height={14} />
              <Skeleton width="68%" height={14} />
              <div className="row">
                <Skeleton width={130} height={12} />
                <Skeleton width={120} height={12} />
                <Skeleton width={90} height={12} />
              </div>
            </div>
          ))}
        </div>
      ) : reports === null ? (
        <section className="admin-panel">
          <ErrorState
            title="We couldn't load the rider reports"
            message={error || "The reports list is unavailable right now. Check the connection and try again."}
            onRetry={onRetry}
          />
        </section>
      ) : (
        <>
          <div className="admin-toolbar admin-toolbar--reports">
            <div className="admin-reportfilter">
              <SegmentedControl<ReportFilter>
                options={filterOptions}
                value={filter}
                onChange={setFilter}
                ariaLabel="Filter reports by status"
              />
            </div>
            <div className="admin-reportcount" role="status" aria-live="polite">
              Showing <strong>{filtered.length}</strong> of {total} report{total === 1 ? "" : "s"}
            </div>
          </div>

          {error && (
            <div className="admin-inlineerr" role="status">
              <CircleAlert size={15} aria-hidden="true" />
              <span>Couldn&apos;t refresh reports — showing the last update. {error}</span>
            </div>
          )}

          {filtered.length === 0 ? (
            <section className="admin-panel">
              <EmptyState
                icon={emptyCopy.icon}
                title={emptyCopy.title}
                description={emptyCopy.description}
                action={
                  filter === "open" && resolvedCount > 0 ? (
                    <Button variant="secondary" size="sm" onClick={() => setFilter("resolved")}>
                      View resolved reports
                    </Button>
                  ) : filter === "resolved" && openCount > 0 ? (
                    <Button variant="secondary" size="sm" onClick={() => setFilter("open")}>
                      View open reports
                    </Button>
                  ) : undefined
                }
              />
            </section>
          ) : (
            <ul className="admin-reportcards">
              {filtered.map((report) => {
                const open = report.status === "open";
                const metaBits: string[] = [];
                if (report.route_code) {
                  metaBits.push(`${report.route_code}${report.bus_label ? ` · ${report.bus_label}` : ""}`);
                } else if (report.bus_label) {
                  metaBits.push(report.bus_label);
                }
                if (report.route_name) metaBits.push(report.route_name);
                return (
                  <li key={report.id}>
                    <article
                      className={`admin-reportcard ${open ? "is-open" : ""}`.trim()}
                      aria-labelledby={`report-${report.id}-ref`}
                    >
                      <header className="admin-reportcard__head">
                        <div className="admin-reportcard__idgroup">
                          <span className={`admin-reportcard__icon admin-reportcard__icon--${open ? "open" : "done"}`} aria-hidden="true">
                            {categoryIcon(report.category, 18)}
                          </span>
                          <div className="admin-reportcard__idtext">
                            <div className="admin-reportcard__refline">
                              <span className="mono admin-reportcard__ref" id={`report-${report.id}-ref`}>
                                {report.reference}
                              </span>
                              <ReportCategoryChip category={report.category} />
                            </div>
                            <div className="admin-reportcard__time">
                              {formatDateTime(report.created_at)}
                              <span aria-hidden="true"> · </span>
                              {formatRelative(report.created_at, now)}
                            </div>
                          </div>
                        </div>
                        <ReportStatusBadge report={report} />
                      </header>

                      <blockquote className="admin-reportcard__msg">{report.message}</blockquote>

                      <div className="admin-reportcard__meta">
                        <span className="admin-reportcard__metaitem">
                          <Building2 size={14} aria-hidden="true" />
                          <span>{report.operator_name}</span>
                        </span>
                        <span className="admin-reportcard__metaitem">
                          <UserRound size={14} aria-hidden="true" />
                          <span>{report.driver_name || "Driver not specified"}</span>
                        </span>
                        <span className="admin-reportcard__metaitem">
                          <BusFront size={14} aria-hidden="true" />
                          <span>{metaBits.length > 0 ? metaBits.join(" · ") : "No bus or route linked"}</span>
                        </span>
                      </div>

                      {open ? (
                        <footer className="admin-reportcard__foot">
                          <span className="admin-reportcard__anon">
                            <ShieldCheck size={14} aria-hidden="true" /> Rider report · identity not shared
                          </span>
                          <Button
                            variant="primary"
                            size="sm"
                            icon={<CheckCircle2 size={15} aria-hidden="true" />}
                            onClick={() => onResolve(report)}
                            aria-label={`Resolve report ${report.reference}`}
                          >
                            Resolve report
                          </Button>
                        </footer>
                      ) : (
                        <div className="admin-resolution">
                          <div className="admin-resolution__head">
                            <CheckCircle2 size={15} aria-hidden="true" />
                            <span>
                              Resolved
                              {report.resolved_at
                                ? ` ${formatDateTime(report.resolved_at)} · ${formatRelative(report.resolved_at, now)}`
                                : ""}
                            </span>
                          </div>
                          {report.resolution_note ? (
                            <p className="admin-resolution__note">“{report.resolution_note}”</p>
                          ) : (
                            <p className="admin-resolution__note admin-resolution__note--none">
                              No resolution note was added.
                            </p>
                          )}
                        </div>
                      )}
                    </article>
                  </li>
                );
              })}
            </ul>
          )}
        </>
      )}

      <AdminDemoNote>
        Rider reports are anonymous — reporter identity is never collected or shown to operators or admins. Seed demo
        reports are included (open and resolved). Resolving here updates the operator&apos;s Reports view too.
      </AdminDemoNote>
    </div>
  );
}
