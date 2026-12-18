import { useEffect, useState } from "react";
import {
  CircleCheck,
  Gauge,
  MapPin,
  MessageSquareWarning,
  ShieldAlert,
  TriangleAlert,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { ApiError, api } from "../lib/api";
import type { Report, ReportCategory } from "../lib/types";
import { Button, Sheet } from "./ui";
import "./ReportSheet.css";

const CATEGORIES: { value: ReportCategory; label: string; hint: string; icon: LucideIcon }[] = [
  { value: "reckless_driving", label: "Reckless driving", hint: "Speeding, dangerous overtaking, running lights", icon: Gauge },
  { value: "rude_behaviour", label: "Rude behaviour", hint: "Unpleasant or dismissive treatment", icon: MessageSquareWarning },
  { value: "unsafe_vehicle", label: "Unsafe vehicle", hint: "Brakes, lights, doors or cleanliness", icon: Wrench },
  { value: "missed_stop", label: "Missed my stop", hint: "Drove past or refused to stop", icon: MapPin },
  { value: "other", label: "Something else", hint: "Anything that doesn't fit above", icon: ShieldAlert },
];

export interface ReportSheetProps {
  open: boolean;
  onClose: () => void;
  /** The trip/bus the concern is about (preferred — the server derives driver & operator). */
  tripId?: string | null;
  /** Or report about a specific driver (e.g. from the operator profile). */
  driverId?: string | null;
  /** Or a company-level concern. */
  operatorId?: string | null;
  /** Human context line, e.g. "Bus 101 · LP1 · Tebogo Mokoena" or "Polokwane Metro". */
  contextLabel?: string;
  /** Called with the created report (e.g. to show a toast). */
  onReported?: (report: Report) => void;
}

/**
 * Shared "Report a concern" sheet (v0.2). Used from the live map bus card,
 * the public operator profile and the boarding pass. Reports go to the
 * operator and the TransitHub owner; the rider's identity is never shared.
 */
export default function ReportSheet({
  open,
  onClose,
  tripId,
  driverId,
  operatorId,
  contextLabel,
  onReported,
}: ReportSheetProps) {
  const [category, setCategory] = useState<ReportCategory | "">("");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<Report | null>(null);

  // Reset when the sheet is opened.
  useEffect(() => {
    if (open) {
      setCategory("");
      setMessage("");
      setError(null);
      setSubmitting(false);
      setCreated(null);
    }
  }, [open]);

  const trimmed = message.trim();
  const messageTooShort = trimmed.length > 0 && trimmed.length < 10;
  const hasTarget = Boolean(tripId || driverId || operatorId);
  const canSubmit = !!category && trimmed.length >= 10 && trimmed.length <= 500 && hasTarget && !submitting;

  async function submit() {
    if (!hasTarget) {
      setError("We couldn't tell which bus or operator this is about. Go back and try again.");
      return;
    }
    if (!category) {
      setError("Choose what your concern is about.");
      return;
    }
    if (trimmed.length < 10) {
      setError("Please add a little more detail (at least 10 characters).");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const body = tripId
        ? { category, message: trimmed, trip_id: tripId }
        : driverId
          ? { category, message: trimmed, driver_id: driverId }
          : { category, message: trimmed, operator_id: operatorId };
      const res = await api.createReport(body);
      setCreated(res.report);
      onReported?.(res.report);
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.status === 429 || e.code === "TOO_MANY_REPORTS") {
          setError("You've sent a few reports already. Please wait a while before sending another one.");
        } else if (e.code === "NETWORK") {
          setError("Can't reach TransitHub right now. Check your connection and try again.");
        } else {
          setError(e.message || "We couldn't send your report. Please try again.");
        }
      } else {
        setError("We couldn't send your report. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title={created ? "Report sent" : "Report a concern"}>
      {created ? (
        <div className="report-success" role="status" aria-live="polite">
          <div className="report-success__icon">
            <CircleCheck size={28} aria-hidden="true" />
          </div>
          <h3 className="h2">Thank you — we've got it.</h3>
          <p className="muted">
            The operator and the TransitHub team will review your report. Your reference is{" "}
            <strong className="mono">{created.reference}</strong>.
          </p>
          <p className="report-success__note">
            We don't share your name or number with the driver. <br />
            In an emergency, always call <a href="tel:10111">10111</a> (police) or <a href="tel:10177">10177</a>{" "}
            (ambulance) first.
          </p>
          <Button full variant="primary" onClick={onClose}>
            Done
          </Button>
        </div>
      ) : (
        <div className="report-form">
          {contextLabel && (
            <div className="report-context">
              <span className="report-context__label">About</span>
              <span className="report-context__value">{contextLabel}</span>
            </div>
          )}
          <p className="report-intro">
            Tell us what happened. Reports go to the operator and the TransitHub team.{" "}
            <strong>Your name and number are never shared.</strong>
          </p>

          <fieldset className="report-fieldset">
            <legend className="report-legend">What is your concern about?</legend>
            <div className="report-cats" role="radiogroup" aria-label="Concern type">
              {CATEGORIES.map((c) => {
                const Icon = c.icon;
                const selected = category === c.value;
                return (
                  <label key={c.value} className={`report-cat ${selected ? "is-selected" : ""}`.trim()}>
                    <input
                      type="radio"
                      name="report-category"
                      value={c.value}
                      checked={selected}
                      onChange={() => {
                        setCategory(c.value);
                        setError(null);
                      }}
                    />
                    <span className="report-cat__icon" aria-hidden="true">
                      <Icon size={18} />
                    </span>
                    <span className="report-cat__text">
                      <span className="report-cat__label">{c.label}</span>
                      <span className="report-cat__hint">{c.hint}</span>
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>

          <div className="field">
            <label className="label" htmlFor="report-message">
              What happened?
            </label>
            <textarea
              id="report-message"
              className="input report-textarea"
              rows={4}
              maxLength={500}
              placeholder="For example: the bus drove through a red robot near Seshego Circle around 08:15."
              value={message}
              onChange={(e) => {
                setMessage(e.target.value);
                if (error) setError(null);
              }}
              aria-describedby="report-message-help"
              aria-invalid={messageTooShort || undefined}
            />
            <div className="between report-help-row" id="report-message-help">
              <span className="help">Please don't include anyone's phone number or ID number.</span>
              <span className={`report-count ${messageTooShort || trimmed.length > 500 ? "is-bad" : ""}`.trim()}>
                {trimmed.length}/500
              </span>
            </div>
          </div>

          {error && (
            <div className="report-error" role="alert">
              <TriangleAlert size={16} aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          <div className="report-actions">
            <Button variant="secondary" full onClick={onClose} disabled={submitting}>
              Cancel
            </Button>
            <Button variant="primary" full onClick={() => void submit()} loading={submitting} disabled={!canSubmit}>
              Send report
            </Button>
          </div>
          <p className="report-fine">
            Pilot demo: reports are stored in this pilot's database and reviewed by the operator. In an emergency call
            10111 (police) or 10177 (ambulance).
          </p>
        </div>
      )}
    </Sheet>
  );
}
