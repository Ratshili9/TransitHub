import { useState } from "react";
import { CheckCircle2, Info, Megaphone, Send, TriangleAlert } from "lucide-react";
import { Button, Sheet } from "../../components/ui";
import { api } from "../../lib/api";
import type { DriverManifest } from "../../lib/types";
import {
  DriverAlertRow,
  driverErrorText,
  INCIDENT_META,
  INCIDENT_ORDER,
  InlineError,
  type IncidentKind,
} from "./driverUi";

const MESSAGE_MAX = 240;
const MESSAGE_MIN = 3;

/**
 * Incident reporting → service alerts. Breakdown/accident/diversion suspend the
 * trip on the map; delay keeps it running. Active route + trip alerts are listed
 * below so the driver sees exactly what passengers are being told.
 */
export default function IncidentCard({
  manifest,
  refresh,
  notify,
}: {
  manifest: DriverManifest;
  refresh: () => Promise<unknown>;
  notify: (message: string) => void;
}) {
  const { trip, route, alerts } = manifest;
  const [openType, setOpenType] = useState<IncidentKind | null>(null);
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [sheetError, setSheetError] = useState<string | null>(null);

  const activeAlerts = alerts ?? [];
  const canReport = trip.status === "running" || trip.status === "suspended";
  const meta = openType ? INCIDENT_META[openType] : null;
  const trimmedLen = message.trim().length;
  const valid = trimmedLen >= MESSAGE_MIN && trimmedLen <= MESSAGE_MAX;

  const openIncident = (kind: IncidentKind) => {
    if (!canReport) return;
    setOpenType(kind);
    setTitle("");
    setMessage(INCIDENT_META[kind].suggestedMessage);
    setSheetError(null);
  };

  const closeIncident = () => {
    if (sending) return;
    setOpenType(null);
    setSheetError(null);
  };

  const submit = async () => {
    if (!openType || !meta || sending) return;
    if (!valid) return;
    const kind = openType;
    setSending(true);
    setSheetError(null);
    try {
      const cleanTitle = title.trim();
      const res = await api.reportIncident(trip.trip_id, {
        type: kind,
        ...(cleanTitle ? { title: cleanTitle } : {}),
        message: message.trim(),
      });
      setOpenType(null);
      await refresh();
      if (kind === "delay") {
        notify("Delay alert sent — passengers can see it now.");
      } else if (res?.trip?.status === "suspended") {
        notify("Alert sent — the bus is paused on the map until you resume.");
      } else {
        notify("Alert sent — passengers can see it now.");
      }
    } catch (err) {
      setSheetError(driverErrorText(err));
      void refresh();
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <section className="dc-card" aria-labelledby="incident-title">
        <div className="dc-head">
          <span className="dc-head__icon dc-head__icon--danger" aria-hidden="true">
            <Megaphone size={18} />
          </span>
          <div className="grow">
            <span className="eyebrow">Incidents &amp; alerts</span>
            <h2 id="incident-title" className="dc-title">
              Report an incident
            </h2>
          </div>
        </div>
        <p className="dc-lead">
          Passengers see this immediately on the map and alerts page. Breakdown, accident and diversion pause the bus
          on the map until you resume.
        </p>

        <div className="incident-grid" role="group" aria-label="Report an incident">
          {INCIDENT_ORDER.map((kind) => {
            const item = INCIDENT_META[kind];
            const Icon = item.Icon;
            return (
              <button
                key={kind}
                type="button"
                className={`incident-btn ${item.suspends ? "incident-btn--pause" : ""}`}
                onClick={() => openIncident(kind)}
                disabled={!canReport}
                aria-label={`Report ${/^[aeiou]/i.test(kind) ? "an" : "a"} ${kind}${
                  item.suspends ? " — pauses the bus on the map" : " — the bus keeps moving"
                }`}
              >
                <span className="incident-btn__icon" aria-hidden="true">
                  <Icon size={18} />
                </span>
                <span className="incident-btn__text">
                  <span className="incident-btn__label">{item.label}</span>
                  <span className="incident-btn__hint">{item.hint}</span>
                </span>
              </button>
            );
          })}
        </div>

        {!canReport && (
          <p className="dc-note">
            <Info size={14} aria-hidden="true" />
            <span>
              {trip.status === "completed"
                ? "This run has ended. Start a new run to report an incident on this bus."
                : "Incidents can only be reported while the run is active. Start the trip first."}
            </span>
          </p>
        )}

        <div className="alerts-block">
          <div className="alerts-block__head">
            <h3 className="alerts-block__title">Active alerts on this trip &amp; route</h3>
            <span className="alerts-block__count">{activeAlerts.length}</span>
          </div>
          {activeAlerts.length > 0 ? (
            <div className="driver-alerts">
              {activeAlerts.map((alert) => (
                <DriverAlertRow key={alert.id} alert={alert} tripId={trip.trip_id} />
              ))}
            </div>
          ) : (
            <p className="alerts-empty">
              <CheckCircle2 size={15} aria-hidden="true" />
              <span>No active alerts for this trip or route.</span>
            </p>
          )}
          <p className="dc-hint">
            Includes operator route alerts and your driver reports. Alerts sent from here expire after 2 hours.
          </p>
        </div>
      </section>

      <Sheet
        open={openType !== null}
        onClose={closeIncident}
        title={meta?.sheetTitle ?? "Report an incident"}
        footer={
          <>
            <Button variant="secondary" onClick={closeIncident} disabled={sending}>
              Cancel
            </Button>
            <Button
              variant={meta?.suspends ? "amber" : "primary"}
              onClick={() => void submit()}
              loading={sending}
              disabled={!canReport || !valid}
              icon={<Send size={15} aria-hidden="true" />}
            >
              Send alert
            </Button>
          </>
        }
      >
        {meta && (
          <div className="driver-sheet">
            <div
              className={`driver-sheet__notice ${
                meta.suspends ? "driver-sheet__notice--amber" : "driver-sheet__notice--info"
              }`}
            >
              {meta.suspends ? <TriangleAlert size={16} aria-hidden="true" /> : <Info size={16} aria-hidden="true" />}
              <p>
                {meta.suspends ? (
                  <>
                    This will <strong>pause the bus on the map</strong> and show a critical alert to passengers straight
                    away. Resume the trip when it&apos;s safe to continue.
                  </>
                ) : (
                  <>
                    The bus keeps moving. Passengers will see a <strong>delay alert</strong> on the map and alerts page
                    straight away.
                  </>
                )}
              </p>
            </div>

            <div className="field">
              <label className="label" htmlFor="incident-alert-title">
                Title <span className="driver-sheet__optional">optional</span>
              </label>
              <input
                id="incident-alert-title"
                className="input"
                type="text"
                value={title}
                maxLength={100}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={`e.g. ${meta.label} on ${route.code}`}
                autoComplete="off"
              />
            </div>

            <div className="field">
              <div className="driver-sheet__labelrow">
                <label className="label" htmlFor="incident-message">
                  Message for passengers
                </label>
                <span className={`driver-sheet__count ${trimmedLen < MESSAGE_MIN ? "is-low" : ""}`}>
                  {message.length}/{MESSAGE_MAX}
                </span>
              </div>
              <textarea
                id="incident-message"
                className="input driver-textarea"
                rows={4}
                value={message}
                maxLength={MESSAGE_MAX}
                onChange={(e) => setMessage(e.target.value)}
                aria-invalid={!valid || undefined}
                aria-describedby="incident-message-help"
              />
              <p id="incident-message-help" className="driver-sheet__help">
                3–240 characters. Keep it short and tell passengers what to do next.
              </p>
              {trimmedLen < MESSAGE_MIN && (
                <p className="error-text" role="alert">
                  Add at least 3 characters so passengers know what&apos;s happening.
                </p>
              )}
            </div>

            <InlineError message={sheetError} />
            {!canReport && (
              <p className="driver-sheet__muted">
                This trip is no longer active, so the alert can&apos;t be sent. Close this and check the trip status.
              </p>
            )}
          </div>
        )}
      </Sheet>
    </>
  );
}
