import { useState } from "react";
import type { FormEvent } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  CalendarClock,
  CircleAlert,
  Eye,
  Info,
  Megaphone,
  Sparkles,
} from "lucide-react";
import { Button } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import type { Ad, AdCreateRequest } from "../../lib/types";
import { AdminModal } from "./adminUi";

type FieldKey = "advertiser" | "title" | "body" | "cta_label" | "cta_url" | "starts" | "ends";
type Errors = Partial<Record<FieldKey, string>>;

interface FormValues {
  advertiser: string;
  title: string;
  body: string;
  cta_label: string;
  cta_url: string;
  starts: string;
  ends: string;
}

const FIELD_ORDER: { key: FieldKey; id: string }[] = [
  { key: "advertiser", id: "ad-advertiser" },
  { key: "title", id: "ad-title" },
  { key: "body", id: "ad-body" },
  { key: "cta_label", id: "ad-cta-label" },
  { key: "cta_url", id: "ad-cta-url" },
  { key: "starts", id: "ad-starts" },
  { key: "ends", id: "ad-ends" },
];

function validCtaUrl(raw: string): boolean {
  if (!raw || raw.length > 200) return false;
  if (/\s/.test(raw)) return false;
  if (raw.startsWith("/")) return !raw.startsWith("//");
  try {
    const url = new URL(raw);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

function toIso(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toISOString();
}

function validate(values: FormValues): { errors: Errors; payload?: AdCreateRequest } {
  const errors: Errors = {};

  const advertiser = values.advertiser.trim();
  if (advertiser.length < 2) errors.advertiser = "Enter the advertiser's name (2–50 characters).";
  else if (advertiser.length > 50) errors.advertiser = "Keep the advertiser's name to 50 characters or fewer.";

  const title = values.title.trim();
  if (title.length < 2) errors.title = "Add a headline (2–60 characters).";
  else if (title.length > 60) errors.title = "Keep the headline to 60 characters or fewer.";

  const body = values.body.trim();
  if (body.length < 5) errors.body = "Write the ad body (at least 5 characters).";
  else if (body.length > 160) errors.body = "Keep the ad body to 160 characters or fewer.";

  const ctaLabel = values.cta_label.trim();
  if (ctaLabel.length < 1) errors.cta_label = "Add a short button label, e.g. “See bundles”.";
  else if (ctaLabel.length > 24) errors.cta_label = "Keep the button label to 24 characters or fewer.";

  const ctaUrl = values.cta_url.trim();
  if (!ctaUrl) errors.cta_url = "Add a link starting with https:// or a path like /routes.";
  else if (!validCtaUrl(ctaUrl)) errors.cta_url = "Enter a valid https:// link or an in-app path like /routes.";

  const startsIso = toIso(values.starts);
  const endsIso = toIso(values.ends);
  if (values.starts && !startsIso) errors.starts = "Enter a valid start date and time.";
  if (values.ends && !endsIso) errors.ends = "Enter a valid end date and time.";
  if (startsIso && endsIso && new Date(endsIso).getTime() <= new Date(startsIso).getTime()) {
    errors.ends = "The end time must be after the start time.";
  }

  if (Object.keys(errors).length > 0) return { errors };

  const payload: AdCreateRequest = {
    advertiser,
    title,
    body,
    cta_label: ctaLabel,
    cta_url: ctaUrl,
    starts_at: startsIso,
    ends_at: endsIso,
  };
  return { errors, payload };
}

export interface AdminAdModalProps {
  onClose: () => void;
  onCreated: (ad: Ad) => Promise<void> | void;
  onSessionLost: () => void;
}

/**
 * New ad dialog: validated form + a live preview that mirrors the Sponsored
 * card riders see on passenger Home. Dates are entered as local datetime-local
 * and sent as ISO strings.
 */
export default function AdminAdModal({ onClose, onCreated, onSessionLost }: AdminAdModalProps) {
  const [values, setValues] = useState<FormValues>({
    advertiser: "",
    title: "",
    body: "",
    cta_label: "",
    cta_url: "",
    starts: "",
    ends: "",
  });
  const [errors, setErrors] = useState<Errors>({});
  const [busy, setBusy] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const setField = <K extends keyof FormValues>(key: K, value: FormValues[K]) => {
    setValues((previous) => ({ ...previous, [key]: value }));
    setSubmitError(null);
    setErrors((previous) => {
      if (!(key in previous)) return previous;
      const next = { ...previous };
      delete next[key as FieldKey];
      return next;
    });
  };

  const errorCount = Object.keys(errors).length;
  const previewAdvertiser = values.advertiser.trim() || "Your advertiser";
  const previewTitle = values.title.trim() || "Your headline goes here";
  const previewBody = values.body.trim() || "Tell riders what the offer is in a sentence or two.";
  const previewCta = values.cta_label.trim() || "See offer";
  const previewExternal = /^https?:\/\//i.test(values.cta_url.trim());

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const checked = validate(values);
    setErrors(checked.errors);
    if (!checked.payload) {
      setSubmitError(null);
      const first = FIELD_ORDER.find((field) => checked.errors[field.key]);
      if (first) document.getElementById(first.id)?.focus();
      return;
    }
    setBusy(true);
    setSubmitError(null);
    try {
      const response = await api.createAdminAd(checked.payload);
      await onCreated(response.ad);
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        onSessionLost();
        return;
      }
      setSubmitError(caught instanceof ApiError ? caught.message : "We couldn't create this ad. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AdminModal
      open
      title="New ad"
      subtitle="Create a Sponsored card for passenger Home. Riders always see the “Sponsored · Demo sponsor” label."
      icon={<Megaphone size={19} aria-hidden="true" />}
      size="xl"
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
            form="new-ad-form"
            loading={busy}
            icon={<Sparkles size={16} aria-hidden="true" />}
          >
            Create ad
          </Button>
        </div>
      }
    >
      <div className="admin-admodal">
        <form id="new-ad-form" className="admin-form admin-adform" onSubmit={(event) => void handleSubmit(event)} noValidate>
          {errorCount > 0 && (
            <div className="notice notice--danger admin-formalert" role="alert">
              <CircleAlert size={16} aria-hidden="true" />
              <div>Please fix the highlighted fields below.</div>
            </div>
          )}
          {submitError && (
            <div className="notice notice--danger admin-formalert" role="alert">
              <CircleAlert size={16} aria-hidden="true" />
              <div>{submitError}</div>
            </div>
          )}

          <div className="field">
            <label className="label" htmlFor="ad-advertiser">
              Advertiser <span className="admin-req" aria-hidden="true">*</span>
            </label>
            <input
              id="ad-advertiser"
              className="input"
              value={values.advertiser}
              onChange={(event) => setField("advertiser", event.target.value)}
              placeholder="e.g. Baobab Mobile"
              maxLength={50}
              autoComplete="off"
              data-autofocus=""
              aria-required="true"
              aria-invalid={errors.advertiser ? true : undefined}
              aria-describedby={errors.advertiser ? "ad-advertiser-error" : undefined}
            />
            {errors.advertiser && (
              <p className="error-text" id="ad-advertiser-error">
                <CircleAlert size={13} aria-hidden="true" /> {errors.advertiser}
              </p>
            )}
          </div>

          <div className="field">
            <label className="label" htmlFor="ad-title">
              Headline <span className="admin-req" aria-hidden="true">*</span>
            </label>
            <input
              id="ad-title"
              className="input"
              value={values.title}
              onChange={(event) => setField("title", event.target.value)}
              placeholder="e.g. Data that goes the distance"
              maxLength={60}
              autoComplete="off"
              aria-required="true"
              aria-invalid={errors.title ? true : undefined}
              aria-describedby={errors.title ? "ad-title-error" : undefined}
            />
            {errors.title && (
              <p className="error-text" id="ad-title-error">
                <CircleAlert size={13} aria-hidden="true" /> {errors.title}
              </p>
            )}
          </div>

          <div className="field">
            <div className="admin-labelrow">
              <label className="label" htmlFor="ad-body">
                Body <span className="admin-req" aria-hidden="true">*</span>
              </label>
              <span
                className={`admin-counter ${values.body.length > 0 && values.body.trim().length < 5 ? "is-warn" : ""}`.trim()}
                aria-hidden="true"
              >
                {values.body.length}/160
              </span>
            </div>
            <textarea
              id="ad-body"
              className="input admin-textarea"
              rows={3}
              value={values.body}
              onChange={(event) => setField("body", event.target.value)}
              placeholder="e.g. Grab a 5GB bundle for the ride — from R49. Demo sponsor."
              maxLength={160}
              aria-required="true"
              aria-invalid={errors.body ? true : undefined}
              aria-describedby={errors.body ? "ad-body-error" : "ad-body-help"}
            />
            {errors.body ? (
              <p className="error-text" id="ad-body-error">
                <CircleAlert size={13} aria-hidden="true" /> {errors.body}
              </p>
            ) : (
              <p className="help" id="ad-body-help">
                5–160 characters. Keep it short and clear — mention “Demo sponsor” if it&apos;s fictional.
              </p>
            )}
          </div>

          <div className="admin-formgrid">
            <div className="field">
              <label className="label" htmlFor="ad-cta-label">
                CTA label <span className="admin-req" aria-hidden="true">*</span>
              </label>
              <input
                id="ad-cta-label"
                className="input"
                value={values.cta_label}
                onChange={(event) => setField("cta_label", event.target.value)}
                placeholder="e.g. See bundles"
                maxLength={24}
                autoComplete="off"
                aria-required="true"
                aria-invalid={errors.cta_label ? true : undefined}
                aria-describedby={errors.cta_label ? "ad-cta-label-error" : "ad-cta-label-help"}
              />
              {errors.cta_label ? (
                <p className="error-text" id="ad-cta-label-error">
                  <CircleAlert size={13} aria-hidden="true" /> {errors.cta_label}
                </p>
              ) : (
                <p className="help" id="ad-cta-label-help">
                  Short button text, up to 24 characters.
                </p>
              )}
            </div>

            <div className="field">
              <label className="label" htmlFor="ad-cta-url">
                CTA link <span className="admin-req" aria-hidden="true">*</span>
              </label>
              <input
                id="ad-cta-url"
                className="input"
                value={values.cta_url}
                onChange={(event) => setField("cta_url", event.target.value)}
                placeholder="https://example.com/offer or /routes"
                maxLength={200}
                autoComplete="off"
                spellCheck={false}
                aria-required="true"
                aria-invalid={errors.cta_url ? true : undefined}
                aria-describedby={errors.cta_url ? "ad-cta-url-error" : "ad-cta-url-help"}
              />
              {errors.cta_url ? (
                <p className="error-text" id="ad-cta-url-error">
                  <CircleAlert size={13} aria-hidden="true" /> {errors.cta_url}
                </p>
              ) : (
                <p className="help" id="ad-cta-url-help">
                  An https:// link opens in a new tab; a /path opens in the app.
                </p>
              )}
            </div>
          </div>

          <div className="admin-formgrid">
            <div className="field">
              <label className="label" htmlFor="ad-starts">
                Starts <span className="admin-optional">(optional)</span>
              </label>
              <input
                id="ad-starts"
                className="input"
                type="datetime-local"
                value={values.starts}
                onChange={(event) => setField("starts", event.target.value)}
                aria-invalid={errors.starts ? true : undefined}
                aria-describedby={errors.starts ? "ad-starts-error" : "ad-schedule-help"}
              />
              {errors.starts && (
                <p className="error-text" id="ad-starts-error">
                  <CircleAlert size={13} aria-hidden="true" /> {errors.starts}
                </p>
              )}
            </div>
            <div className="field">
              <label className="label" htmlFor="ad-ends">
                Ends <span className="admin-optional">(optional)</span>
              </label>
              <input
                id="ad-ends"
                className="input"
                type="datetime-local"
                value={values.ends}
                onChange={(event) => setField("ends", event.target.value)}
                aria-invalid={errors.ends ? true : undefined}
                aria-describedby={errors.ends ? "ad-ends-error" : "ad-schedule-help"}
              />
              {errors.ends && (
                <p className="error-text" id="ad-ends-error">
                  <CircleAlert size={13} aria-hidden="true" /> {errors.ends}
                </p>
              )}
            </div>
          </div>
          <p className="help admin-schedulehelp" id="ad-schedule-help">
            <CalendarClock size={13} aria-hidden="true" /> Leave both blank for “Always on”. Times use your device
            timezone; if both are set, the end must be after the start.
          </p>
        </form>

        <aside className="admin-adpreview" aria-label="Ad preview">
          <div className="admin-adpreview__head">
            <span className="admin-adpreview__headlabel">
              <Eye size={14} aria-hidden="true" /> Live preview
            </span>
            <span className="admin-adpreview__headmeta">Passenger Home</span>
          </div>
          <div className="admin-adpreview__card">
            <span className="admin-adpreview__sponsored">
              <Sparkles size={12} aria-hidden="true" /> Sponsored · Demo sponsor
            </span>
            <span className="admin-adpreview__advertiser">{previewAdvertiser}</span>
            <h3 className="admin-adpreview__title">{previewTitle}</h3>
            <p className="admin-adpreview__body">{previewBody}</p>
            <span className="admin-adpreview__cta">
              {previewCta}
              {previewExternal ? (
                <ArrowUpRight size={14} aria-hidden="true" />
              ) : (
                <ArrowRight size={14} aria-hidden="true" />
              )}
            </span>
          </div>
          <p className="admin-adpreview__hint">
            <Info size={13} aria-hidden="true" />
            <span>
              Only active, in-schedule ads appear on Home. Riders always see the “Sponsored · Demo sponsor” label, and
              external links open in a new tab.
            </span>
          </p>
        </aside>
      </div>
    </AdminModal>
  );
}
