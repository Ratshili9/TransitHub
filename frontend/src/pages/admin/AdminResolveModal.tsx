import { useState } from "react";
import type { FormEvent } from "react";
import { BusFront, Building2, CheckCircle2, CircleAlert, UserRound } from "lucide-react";
import { Button } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import type { Report } from "../../lib/types";
import { AdminModal, ReportCategoryChip } from "./adminUi";

export interface AdminResolveModalProps {
  report: Report;
  onClose: () => void;
  onResolved: (report: Report) => Promise<void> | void;
  onAlreadyResolved: () => Promise<void> | void;
  onSessionLost: () => void;
}

/**
 * Resolve a rider report with an optional note (≤300 chars). The note is
 * stored on the report and visible to the operator; riders never see it.
 */
export default function AdminResolveModal({
  report,
  onClose,
  onResolved,
  onAlreadyResolved,
  onSessionLost,
}: AdminResolveModalProps) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [noteError, setNoteError] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const trimmed = note.trim();
    if (trimmed.length > 300) {
      setNoteError("Keep the resolution note to 300 characters or fewer.");
      document.getElementById("resolve-note")?.focus();
      return;
    }
    setBusy(true);
    setError(null);
    setNoteError(null);
    try {
      const response = await api.resolveAdminReport(report.id, trimmed || undefined);
      await onResolved(response.report);
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        onSessionLost();
        return;
      }
      if (caught instanceof ApiError && caught.code === "ALREADY_RESOLVED") {
        await onAlreadyResolved();
        return;
      }
      setError(caught instanceof ApiError ? caught.message : "We couldn't resolve this report. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const metaBits: string[] = [];
  if (report.route_code) metaBits.push(`${report.route_code}${report.bus_label ? ` · ${report.bus_label}` : ""}`);
  else if (report.bus_label) metaBits.push(report.bus_label);
  if (report.route_name) metaBits.push(report.route_name);

  return (
    <AdminModal
      open
      title={`Resolve ${report.reference}`}
      subtitle="Mark this rider concern as handled. Your note is saved on the report for the operator."
      icon={<CheckCircle2 size={19} aria-hidden="true" />}
      size="md"
      busy={busy}
      onClose={onClose}
      footer={
        <div className="admin-modal__actions">
          <Button variant="secondary" onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button
            variant="primary"
            type="submit"
            form="resolve-report-form"
            loading={busy}
            icon={<CheckCircle2 size={16} aria-hidden="true" />}
          >
            Mark as resolved
          </Button>
        </div>
      }
    >
      <form id="resolve-report-form" className="admin-form" onSubmit={(event) => void handleSubmit(event)} noValidate>
        <div className="admin-resolvesum">
          <div className="admin-resolvesum__top">
            <ReportCategoryChip category={report.category} />
            <span className="admin-resolvesum__ref mono">{report.reference}</span>
          </div>
          <blockquote className="admin-resolvesum__msg">{report.message}</blockquote>
          <div className="admin-resolvesum__meta">
            <span>
              <Building2 size={13} aria-hidden="true" /> {report.operator_name}
            </span>
            <span>
              <UserRound size={13} aria-hidden="true" /> {report.driver_name || "Driver not specified"}
            </span>
            <span>
              <BusFront size={13} aria-hidden="true" /> {metaBits.length > 0 ? metaBits.join(" · ") : "No bus or route linked"}
            </span>
          </div>
        </div>

        {error && (
          <div className="notice notice--danger admin-formalert" role="alert">
            <CircleAlert size={16} aria-hidden="true" />
            <div>{error}</div>
          </div>
        )}

        <div className="field">
          <div className="admin-labelrow">
            <label className="label" htmlFor="resolve-note">
              Resolution note <span className="admin-optional">(optional)</span>
            </label>
            <span className={`admin-counter ${note.length > 300 ? "is-warn" : ""}`.trim()} aria-hidden="true">
              {note.length}/300
            </span>
          </div>
          <textarea
            id="resolve-note"
            className="input admin-textarea"
            rows={4}
            value={note}
            onChange={(event) => {
              setNote(event.target.value);
              if (noteError) setNoteError(null);
              if (error) setError(null);
            }}
            placeholder="e.g. Spoke to the driver about the incident and reminded the team about indicating at stops."
            maxLength={300}
            data-autofocus=""
            aria-invalid={noteError ? true : undefined}
            aria-describedby={noteError ? "resolve-note-error" : "resolve-note-help"}
          />
          {noteError ? (
            <p className="error-text" id="resolve-note-error">
              <CircleAlert size={13} aria-hidden="true" /> {noteError}
            </p>
          ) : (
            <p className="help" id="resolve-note-help">
              Shown on the report in the operator&apos;s Reports view and in this console. Riders don&apos;t see this
              note. You can resolve without a note.
            </p>
          )}
        </div>

        <div className="admin-resolutionhint">
          <CheckCircle2 size={14} aria-hidden="true" />
          <span>
            Resolving moves this report to <strong>Resolved</strong> for everyone. It can&apos;t be reopened from the
            console.
          </span>
        </div>
      </form>
    </AdminModal>
  );
}
