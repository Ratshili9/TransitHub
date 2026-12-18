import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import { AlertCircle, CheckCircle2, Megaphone, Send } from "lucide-react";
import { Badge, Button } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import { formatTime } from "../../lib/format";
import type { AlertType, OperatorRoutePerf, ServiceAlert } from "../../lib/types";
import { ALERT_TYPES, alertTypeMeta, severityMeta } from "./operatorMeta";

const TITLE_MAX = 60;
const MESSAGE_MAX = 240;
const MESSAGE_MIN = 3;

const DURATIONS: { value: number; label: string }[] = [
  { value: 15, label: "15 min" },
  { value: 30, label: "30 min" },
  { value: 60, label: "1 hour" },
  { value: 120, label: "2 hours" },
  { value: 240, label: "4 hours" },
];

interface FieldErrors {
  route?: string;
  type?: string;
  title?: string;
  message?: string;
  duration?: string;
}

export interface AlertComposerProps {
  operatorName: string;
  routes: Pick<OperatorRoutePerf, "route_id" | "route_code" | "route_name" | "color" | "kind">[];
  variant: "inline" | "modal";
  onPublished: (alert: ServiceAlert) => Promise<void> | void;
  onCancel?: () => void;
  onBusyChange?: (busy: boolean) => void;
  /** Called when the operator session has expired / been suspended (401/403). */
  onAuthLost?: (caught?: unknown) => void;
  initialRouteId?: string | null;
}

/**
 * Publish-a-service-alert form, shared by the Alerts workspace (inline card)
 * and the Overview "New alert" dialog. Client-side validation mirrors the API
 * contract (title 1–60, message 3–240, duration 15–240, route belongs to operator).
 */
export default function AlertComposer({
  operatorName,
  routes,
  variant,
  onPublished,
  onCancel,
  onBusyChange,
  onAuthLost,
  initialRouteId = null,
}: AlertComposerProps) {
  const uid = useId();
  const [routeId, setRouteId] = useState<string>(initialRouteId ?? "");
  const [type, setType] = useState<AlertType>("delay");
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [duration, setDuration] = useState<number>(60);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState<{ title: string; code: string | null; expiresAt: string | null } | null>(null);

  const titleRef = useRef<HTMLInputElement>(null);
  const messageRef = useRef<HTMLTextAreaElement>(null);
  const routeRef = useRef<HTMLSelectElement>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const typeMeta = alertTypeMeta(type);
  const severity = severityMeta(typeMeta.severity);
  const selectedRoute = routes.find((route) => route.route_id === routeId);
  const expiresAtLabel = formatTime(new Date(Date.now() + duration * 60_000).toISOString());
  const dirty = Boolean(title || message || routeId || type !== "delay" || duration !== 60);

  function clearFeedback() {
    setApiError(null);
    setSuccess(null);
  }

  function resetForm() {
    setRouteId(initialRouteId ?? "");
    setType("delay");
    setTitle("");
    setMessage("");
    setDuration(60);
    setErrors({});
    setApiError(null);
  }

  function validate(): FieldErrors {
    const next: FieldErrors = {};
    const trimmedTitle = title.trim();
    const trimmedMessage = message.trim();
    if (!trimmedTitle) next.title = "Add a short headline so passengers know what's happening.";
    else if (trimmedTitle.length > TITLE_MAX) next.title = `Keep the headline to ${TITLE_MAX} characters or fewer.`;
    if (!trimmedMessage) next.message = "Add a message telling passengers what's happening and what to do.";
    else if (trimmedMessage.length < MESSAGE_MIN) next.message = "Add a little more detail — at least 3 characters.";
    else if (trimmedMessage.length > MESSAGE_MAX) next.message = `Keep the message to ${MESSAGE_MAX} characters or fewer.`;
    if (routeId && !routes.some((route) => route.route_id === routeId)) {
      next.route = "Choose one of this operator's routes, or all routes.";
    }
    if (!ALERT_TYPES.includes(type)) next.type = "Choose an alert type.";
    if (!DURATIONS.some((option) => option.value === duration)) next.duration = "Choose how long the alert should stay live.";
    return next;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    const next = validate();
    setErrors(next);
    setApiError(null);
    if (next.title || next.message || next.route || next.type || next.duration) {
      if (next.title) titleRef.current?.focus();
      else if (next.message) messageRef.current?.focus();
      else if (next.route) routeRef.current?.focus();
      return;
    }

    setSubmitting(true);
    setSuccess(null);
    onBusyChange?.(true);
    try {
      const response = await api.createOperatorAlert({
        route_id: routeId || null,
        type,
        title: title.trim(),
        message: message.trim(),
        expires_in_minutes: duration,
      });
      if (!mountedRef.current) {
        await onPublished(response.alert);
        return;
      }
      setSuccess({
        title: response.alert.title,
        code: response.alert.route_code,
        expiresAt: response.alert.expires_at,
      });
      setTitle("");
      setMessage("");
      setType("delay");
      setRouteId(initialRouteId ?? "");
      setDuration(60);
      setErrors({});
      await onPublished(response.alert);
      if (mountedRef.current) titleRef.current?.focus();
    } catch (error) {
      if (isAuthError(error as ApiError)) {
        onAuthLost?.(error);
        return;
      }
      if (mountedRef.current) {
        setApiError(
          error instanceof ApiError
            ? error.message
            : "We couldn't publish the alert. Check your connection and try again."
        );
      }
    } finally {
      if (mountedRef.current) setSubmitting(false);
      onBusyChange?.(false);
    }
  }

  return (
    <section className={`op-compose ${variant === "modal" ? "op-compose--modal" : "op-card"}`.trim()} aria-labelledby={`${uid}-compose-title`}>
      {variant === "inline" && (
        <header className="op-compose__head">
          <span className="op-compose__icon" aria-hidden="true">
            <Megaphone size={18} />
          </span>
          <div>
            <h2 className="op-card__title" id={`${uid}-compose-title`}>
              Publish an alert
            </h2>
            <p className="op-card__sub">
              Passengers see this immediately on Home, route pages and the alerts feed.
            </p>
          </div>
        </header>
      )}

      {success && (
        <div className="op-success" role="status" aria-live="polite">
          <CheckCircle2 size={17} aria-hidden="true" />
          <div>
            <strong>Alert published.</strong>{" "}
            <span>
              “{success.title}” is live now
              {success.code ? ` on ${success.code} route pages, Home and the alerts page` : " on Home and the alerts page"}
              {success.expiresAt ? ` · ends ${formatTime(success.expiresAt)}` : ""}. You can publish another below.
            </span>
          </div>
        </div>
      )}

      <form className="op-form" onSubmit={handleSubmit} noValidate aria-busy={submitting || undefined}>
        {/* Route ------------------------------------------------------ */}
        <div className="op-field">
          <label className="label" htmlFor={`${uid}-route`}>
            Applies to
          </label>
          <select
            id={`${uid}-route`}
            ref={routeRef}
            className="input select op-select"
            value={routeId}
            onChange={(event) => {
              setRouteId(event.target.value);
              if (errors.route) setErrors((prev) => ({ ...prev, route: undefined }));
              clearFeedback();
            }}
            aria-invalid={errors.route ? true : undefined}
            aria-describedby={`${uid}-route-hint${errors.route ? ` ${uid}-route-error` : ""}`}
            disabled={submitting}
          >
            <option value="">All routes (network-wide)</option>
            {routes.map((route) => (
              <option key={route.route_id} value={route.route_id}>
                {route.route_code} · {route.route_name}
              </option>
            ))}
          </select>
          <p className="op-field__hint" id={`${uid}-route-hint`}>
            {selectedRoute
              ? `Shown on ${selectedRoute.route_code} route pages, Home and the alerts feed as soon as you publish.`
              : "Network-wide — shown on passenger Home and the alerts page as soon as you publish."}
          </p>
          {errors.route && (
            <p className="op-field__error" id={`${uid}-route-error`}>
              <AlertCircle size={13} aria-hidden="true" /> {errors.route}
            </p>
          )}
        </div>

        {/* Type ------------------------------------------------------- */}
        <fieldset className="op-field op-fieldset">
          <legend className="label">Alert type</legend>
          <div className="op-typecards">
            {ALERT_TYPES.map((option) => {
              const meta = alertTypeMeta(option);
              const checked = type === option;
              return (
                <label key={option} className={`op-typecard op-typecard--${meta.tone} ${checked ? "is-checked" : ""}`.trim()}>
                  <input
                    type="radio"
                    name={`${uid}-type`}
                    value={option}
                    checked={checked}
                    onChange={() => {
                      setType(option);
                      if (errors.type) setErrors((prev) => ({ ...prev, type: undefined }));
                      clearFeedback();
                    }}
                    disabled={submitting}
                    className="sr-only"
                  />
                  <span className="op-typecard__icon" aria-hidden="true">
                    {meta.icon}
                  </span>
                  <span className="op-typecard__label">{meta.label}</span>
                </label>
              );
            })}
          </div>
          <p className="op-field__hint op-typehint" aria-live="polite">
            <Badge tone={severity.tone} dot>
              {severity.label}
            </Badge>
            <span>
              {type === "info"
                ? "Informational notice — shown in blue, not as a disruption."
                : type === "delay" || type === "diversion"
                  ? "Shown as an amber warning on passenger screens."
                  : "Shown as a critical red alert on passenger screens."}
            </span>
          </p>
          {errors.type && (
            <p className="op-field__error">
              <AlertCircle size={13} aria-hidden="true" /> {errors.type}
            </p>
          )}
        </fieldset>

        {/* Headline --------------------------------------------------- */}
        <div className="op-field">
          <div className="op-field__labelrow">
            <label className="label" htmlFor={`${uid}-title`}>
              Headline
            </label>
            <span className={`op-counter mono ${title.length >= TITLE_MAX ? "is-limit" : ""}`.trim()} aria-hidden="true">
              {title.length}/{TITLE_MAX}
            </span>
          </div>
          <input
            id={`${uid}-title`}
            ref={titleRef}
            data-autofocus
            className="input"
            type="text"
            value={title}
            maxLength={TITLE_MAX}
            placeholder="e.g. Delays on the LP1 route"
            onChange={(event) => {
              setTitle(event.target.value);
              if (errors.title) setErrors((prev) => ({ ...prev, title: undefined }));
              clearFeedback();
            }}
            aria-required="true"
            aria-invalid={errors.title ? true : undefined}
            aria-describedby={`${uid}-title-hint${errors.title ? ` ${uid}-title-error` : ""}`}
            autoComplete="off"
            disabled={submitting}
          />
          <p className="op-field__hint" id={`${uid}-title-hint`}>
            Short and specific — shown in bold at the top of the alert. Up to {TITLE_MAX} characters.
          </p>
          {errors.title && (
            <p className="op-field__error" id={`${uid}-title-error`}>
              <AlertCircle size={13} aria-hidden="true" /> {errors.title}
            </p>
          )}
        </div>

        {/* Message ---------------------------------------------------- */}
        <div className="op-field">
          <div className="op-field__labelrow">
            <label className="label" htmlFor={`${uid}-message`}>
              Message
            </label>
            <span className={`op-counter mono ${message.length >= MESSAGE_MAX ? "is-limit" : ""}`.trim()} aria-hidden="true">
              {message.length}/{MESSAGE_MAX}
            </span>
          </div>
          <textarea
            id={`${uid}-message`}
            ref={messageRef}
            className="input op-textarea"
            rows={variant === "modal" ? 3 : 4}
            value={message}
            maxLength={MESSAGE_MAX}
            placeholder="What's happening, where, and what passengers should do."
            onChange={(event) => {
              setMessage(event.target.value);
              if (errors.message) setErrors((prev) => ({ ...prev, message: undefined }));
              clearFeedback();
            }}
            aria-required="true"
            aria-invalid={errors.message ? true : undefined}
            aria-describedby={`${uid}-message-hint${errors.message ? ` ${uid}-message-error` : ""}`}
            disabled={submitting}
          />
          <p className="op-field__hint" id={`${uid}-message-hint`}>
            Plain English: what's happening, where, and what passengers should do. Up to {MESSAGE_MAX} characters.
          </p>
          {errors.message && (
            <p className="op-field__error" id={`${uid}-message-error`}>
              <AlertCircle size={13} aria-hidden="true" /> {errors.message}
            </p>
          )}
        </div>

        {/* Duration --------------------------------------------------- */}
        <fieldset className="op-field op-fieldset">
          <legend className="label">Stays live for</legend>
          <div className="op-pills">
            {DURATIONS.map((option) => (
              <label key={option.value} className={`op-pill ${duration === option.value ? "is-checked" : ""}`.trim()}>
                <input
                  type="radio"
                  name={`${uid}-duration`}
                  value={option.value}
                  checked={duration === option.value}
                  onChange={() => {
                    setDuration(option.value);
                    clearFeedback();
                  }}
                  disabled={submitting}
                  className="sr-only"
                />
                {option.label}
              </label>
            ))}
          </div>
          <p className="op-field__hint">
            Expires automatically at {expiresAtLabel} ({duration} minutes from now). You can also resolve it sooner.
          </p>
          {errors.duration && (
            <p className="op-field__error">
              <AlertCircle size={13} aria-hidden="true" /> {errors.duration}
            </p>
          )}
        </fieldset>

        {/* Passenger preview ----------------------------------------- */}
        <div className="op-preview" aria-hidden="true">
          <div className="op-preview__label">
            Passenger preview <span>how it reads in the app</span>
          </div>
          <div className={`op-preview__card op-preview__card--${severity.tone}`}>
            <span className={`op-alert__icon op-alert__icon--${severity.tone}`}>{typeMeta.icon}</span>
            <div className="op-preview__body">
              <div className="op-preview__title">{title.trim() || "Your headline appears here"}</div>
              <div className="op-preview__msg">
                {message.trim() || "Your message to passengers appears here — what's happening and what to do."}
              </div>
              <div className="op-preview__meta">
                {selectedRoute ? selectedRoute.route_code : "Network-wide"} · {typeMeta.label} · Operator update
              </div>
            </div>
          </div>
        </div>

        {apiError && (
          <div className="op-formerror" role="alert">
            <AlertCircle size={16} aria-hidden="true" />
            <div>
              <strong>Couldn't publish the alert.</strong>
              <span>{apiError}</span>
            </div>
          </div>
        )}

        <div className="op-compose__actions">
          {onCancel && (
            <Button variant="secondary" onClick={onCancel} disabled={submitting}>
              Cancel
            </Button>
          )}
          {!onCancel && (
            <Button
              variant="ghost"
              onClick={() => {
                resetForm();
                titleRef.current?.focus();
              }}
              disabled={submitting || !dirty}
            >
              Clear
            </Button>
          )}
          <Button type="submit" variant="primary" loading={submitting} icon={<Send size={15} aria-hidden="true" />}>
            {submitting ? "Publishing…" : "Publish alert"}
          </Button>
        </div>
        <p className="op-compose__foot">
          Published as <strong>{operatorName}</strong> operator update. Driver incidents appear in the active list too.
        </p>
      </form>
    </section>
  );
}
