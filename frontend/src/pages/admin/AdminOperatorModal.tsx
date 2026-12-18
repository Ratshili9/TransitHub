import { useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  CircleAlert,
  EyeOff,
  Info,
  KeyRound,
  Sparkles,
  UserPlus,
} from "lucide-react";
import { Button, SegmentedControl } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import type { AdminOperatorCreateRequest, AdminOperatorSummary, Region } from "../../lib/types";
import {
  DEFAULT_OPERATOR_COLOR,
  OPERATOR_SWATCHES,
  currentYear,
  type ToastTone,
} from "./adminMeta";
import { AdminModal, AdminSecret, CopyCodeButton, OperatorTile } from "./adminUi";

type StarterValue = "" | "polokwane-metro" | "limpopo-coaches";
type FieldKey = "name" | "tagline" | "operating_area" | "color" | "since" | "rating" | "description" | "province";
type Errors = Partial<Record<FieldKey, string>>;

interface FormValues {
  name: string;
  tagline: string;
  kind: "local" | "long_distance";
  province: string;
  operating_area: string;
  color: string;
  since: string;
  rating: string;
  description: string;
  starter_network: StarterValue;
}

const STARTERS: { value: StarterValue; label: string; blurb: string }[] = [
  {
    value: "",
    label: "Start from scratch — add routes later",
    blurb: "Starts with an empty network. The operator can add their own routes, buses and drivers.",
  },
  {
    value: "polokwane-metro",
    label: "Polokwane Metro local starter — copies 3 local routes, buses & drivers (demo)",
    blurb: "Demo copy of Polokwane Metro's 3 local routes, 5 buses and 5 drivers — running from now.",
  },
  {
    value: "limpopo-coaches",
    label: "Limpopo Coaches intercity starter — copies 3 long-distance routes, coaches & drivers (demo)",
    blurb: "Demo copy of Limpopo Coaches' 3 long-distance routes, 3 coaches and 3 drivers — running from now.",
  },
];

const FIELD_ORDER: { key: FieldKey; id: string }[] = [
  { key: "name", id: "onboard-name" },
  { key: "tagline", id: "onboard-tagline" },
  { key: "operating_area", id: "onboard-area" },
  { key: "province", id: "onboard-province" },
  { key: "color", id: "onboard-color" },
  { key: "since", id: "onboard-since" },
  { key: "rating", id: "onboard-rating" },
  { key: "description", id: "onboard-description" },
];

const HEX = /^#[0-9a-fA-F]{6}$/;

function validate(values: FormValues, year: number, regions: Region[]): { errors: Errors; payload?: AdminOperatorCreateRequest } {
  const errors: Errors = {};
  const name = values.name.trim();
  if (name.length < 2) errors.name = "Enter the company name (at least 2 characters).";
  else if (name.length > 60) errors.name = "Keep the company name to 60 characters or fewer.";

  const tagline = values.tagline.trim();
  if (tagline.length < 2) errors.tagline = "Add a short tagline (2–80 characters).";
  else if (tagline.length > 80) errors.tagline = "Keep the tagline to 80 characters or fewer.";

  const area = values.operating_area.trim();
  if (area.length < 2) errors.operating_area = "Say where the company operates, e.g. Polokwane & Capricorn.";
  else if (area.length > 60) errors.operating_area = "Keep the operating area to 60 characters or fewer.";

  const color = values.color.trim();
  if (!HEX.test(color)) errors.color = "Enter a hex colour like #0E6B4F.";

  const since = Number(values.since);
  if (values.since.trim() === "" || !Number.isInteger(since) || since < 1990 || since > year) {
    errors.since = `Enter a year between 1990 and ${year}.`;
  }

  const rating = Number(values.rating);
  if (values.rating.trim() === "" || !Number.isFinite(rating) || rating < 0 || rating > 5) {
    errors.rating = "Enter a demo rating from 0 to 5.";
  }

  const description = values.description.trim();
  if (description.length < 10) errors.description = "Write a short description (at least 10 characters).";
  else if (description.length > 300) errors.description = "Keep the description to 300 characters or fewer.";

  if (!values.province || !regions.some((region) => region.name === values.province)) {
    errors.province = "Choose a province from the list.";
  }

  if (Object.keys(errors).length > 0) return { errors };

  const payload: AdminOperatorCreateRequest = {
    name,
    tagline,
    kind: values.kind,
    province: values.province,
    operating_area: area,
    color: color.toUpperCase(),
    description,
    since,
    rating: Math.round(rating * 10) / 10,
    starter_network: values.starter_network || null,
  };
  return { errors, payload };
}

export interface AdminOperatorModalProps {
  regions: Region[];
  onClose: () => void;
  onOnboarded: (operator: AdminOperatorSummary) => Promise<void> | void;
  onGoToOperators: () => void;
  onGoToRegions: () => void;
  onSessionLost: () => void;
  showToast: (message: string, tone?: ToastTone) => void;
}

/**
 * Onboard operator dialog: validated form on one scrollable panel, then a
 * success panel that reveals the generated access code (and a hidden-region
 * note when the chosen province is still coming soon).
 */
export default function AdminOperatorModal({
  regions,
  onClose,
  onOnboarded,
  onGoToOperators,
  onGoToRegions,
  onSessionLost,
  showToast,
}: AdminOperatorModalProps) {
  const year = currentYear();
  const sortedRegions = [...regions].sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));
  const [values, setValues] = useState<FormValues>({
    name: "",
    tagline: "",
    kind: "local",
    province: sortedRegions[0]?.name ?? "Limpopo",
    operating_area: "",
    color: DEFAULT_OPERATOR_COLOR,
    since: String(year),
    rating: "4.8",
    description: "",
    starter_network: "",
  });
  const [errors, setErrors] = useState<Errors>({});
  const [busy, setBusy] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [result, setResult] = useState<AdminOperatorSummary | null>(null);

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

  const selectedRegion = sortedRegions.find((region) => region.name === values.province);
  const provinceSoon = Boolean(selectedRegion && selectedRegion.status !== "live");
  const starter = STARTERS.find((item) => item.value === values.starter_network) ?? STARTERS[0];
  const errorCount = Object.keys(errors).length;
  const previewColor = HEX.test(values.color.trim()) ? values.color.trim() : DEFAULT_OPERATOR_COLOR;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const checked = validate(values, year, sortedRegions);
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
      const response = await api.createAdminOperator(checked.payload);
      setResult(response.operator);
      await onOnboarded(response.operator);
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        onSessionLost();
        return;
      }
      setSubmitError(
        caught instanceof ApiError ? caught.message : "We couldn't onboard this operator. Please try again."
      );
    } finally {
      setBusy(false);
    }
  };

  const title = result ? "Operator onboarded" : "Onboard operator";
  const subtitle = result
    ? "Share the access code with the company so they can sign in."
    : "Add a bus company to TransitHub. You can copy a demo starter network so they show up live right away.";

  const footer = result ? (
    <div className="admin-modal__actions">
      <Button variant="secondary" onClick={onClose} data-autofocus="">
        Done
      </Button>
      <Button variant="primary" iconRight={<ArrowRight size={16} aria-hidden="true" />} onClick={onGoToOperators}>
        Go to Operators
      </Button>
    </div>
  ) : (
    <div className="admin-modal__actions">
      <Button variant="secondary" onClick={onClose} disabled={busy}>
        Cancel
      </Button>
      <Button
        variant="primary"
        type="submit"
        form="onboard-operator-form"
        loading={busy}
        icon={<UserPlus size={16} aria-hidden="true" />}
      >
        Onboard operator
      </Button>
    </div>
  );

  return (
    <AdminModal
      open
      title={title}
      subtitle={subtitle}
      icon={result ? <CheckCircle2 size={19} aria-hidden="true" /> : <UserPlus size={19} aria-hidden="true" />}
      size="lg"
      busy={busy}
      focusKey={result ? "success" : "form"}
      onClose={onClose}
      footer={footer}
    >
      {result ? (
        <div className="admin-onboard-done" role="status" aria-live="polite">
          <div className="admin-onboard-done__hero">
            <span className="admin-onboard-done__icon" aria-hidden="true">
              <CheckCircle2 size={28} />
            </span>
            <div>
              <h3 className="admin-onboard-done__title">{result.name} is on TransitHub.</h3>
              <p className="admin-onboard-done__sub">
                {result.live
                  ? `Visible to riders in ${result.province} from right now.`
                  : `Created in ${result.province}, but hidden from riders for now.`}
              </p>
            </div>
          </div>

          <AdminSecret code={result.access_code} name={result.name} showToast={showToast} />
          <p className="admin-onboard-done__copy">
            Share this with the company for <Link to="/operator" className="admin-inlinelink">/operator sign-in</Link>.
            Treat it like a password — you can rotate it any time from Operators.
          </p>

          <dl className="admin-onboard-done__stats">
            <div>
              <dt>Routes</dt>
              <dd>{result.routes_count}</dd>
            </div>
            <div>
              <dt>Buses</dt>
              <dd>{result.buses_count}</dd>
            </div>
            <div>
              <dt>Drivers</dt>
              <dd>{result.drivers_count}</dd>
            </div>
            <div>
              <dt>Visibility</dt>
              <dd>{result.live ? "Live to riders" : "Hidden"}</dd>
            </div>
          </dl>

          {!result.live && (
            <div className="notice notice--amber admin-hiddennote" role="status">
              <EyeOff size={16} aria-hidden="true" />
              <div>
                <strong>
                  Hidden for now — {result.province} is Coming soon.
                </strong>{" "}
                Switch {result.province} to Live in Regions to show {result.name} to riders.{" "}
                <button type="button" className="admin-inlinelink admin-inlinelink--btn" onClick={onGoToRegions}>
                  Open Regions <ArrowRight size={13} aria-hidden="true" />
                </button>
              </div>
            </div>
          )}
          {result.live && result.routes_count === 0 && (
            <p className="help">
              This operator started from scratch, so riders in {result.province} won&apos;t see any routes from it
              until its network is added.
            </p>
          )}
        </div>
      ) : (
        <form id="onboard-operator-form" className="admin-form" onSubmit={(event) => void handleSubmit(event)} noValidate>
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
            <label className="label" htmlFor="onboard-name">
              Company name <span className="admin-req" aria-hidden="true">*</span>
            </label>
            <input
              id="onboard-name"
              className="input"
              value={values.name}
              onChange={(event) => setField("name", event.target.value)}
              placeholder="e.g. Kalahari Coaches"
              maxLength={70}
              autoComplete="off"
              data-autofocus=""
              aria-required="true"
              aria-invalid={errors.name ? true : undefined}
              aria-describedby={errors.name ? "onboard-name-error" : undefined}
            />
            {errors.name && (
              <p className="error-text" id="onboard-name-error">
                <CircleAlert size={13} aria-hidden="true" /> {errors.name}
              </p>
            )}
          </div>

          <div className="field">
            <label className="label" htmlFor="onboard-tagline">
              Tagline <span className="admin-req" aria-hidden="true">*</span>
            </label>
            <input
              id="onboard-tagline"
              className="input"
              value={values.tagline}
              onChange={(event) => setField("tagline", event.target.value)}
              placeholder="e.g. Comfort on every road"
              maxLength={90}
              autoComplete="off"
              aria-required="true"
              aria-invalid={errors.tagline ? true : undefined}
              aria-describedby={errors.tagline ? "onboard-tagline-error" : undefined}
            />
            {errors.tagline && (
              <p className="error-text" id="onboard-tagline-error">
                <CircleAlert size={13} aria-hidden="true" /> {errors.tagline}
              </p>
            )}
          </div>

          <div className="admin-formgrid">
            <div className="field">
              <span className="label" id="onboard-kind-label">
                Operator type <span className="admin-req" aria-hidden="true">*</span>
              </span>
              <SegmentedControl<"local" | "long_distance">
                options={[
                  { value: "local", label: "Local bus" },
                  { value: "long_distance", label: "Long-distance coach" },
                ]}
                value={values.kind}
                onChange={(value) => setField("kind", value)}
                ariaLabel="Operator type"
              />
            </div>

            <div className="field">
              <label className="label" htmlFor="onboard-province">
                Province <span className="admin-req" aria-hidden="true">*</span>
              </label>
              <select
                id="onboard-province"
                className="input select"
                value={values.province}
                onChange={(event) => setField("province", event.target.value)}
                aria-required="true"
                aria-invalid={errors.province ? true : undefined}
                aria-describedby={errors.province ? "onboard-province-error" : "onboard-province-help"}
              >
                {sortedRegions.map((region) => (
                  <option key={region.id} value={region.name}>
                    {region.name}
                    {region.status === "live" ? " — live now" : " — coming soon"}
                  </option>
                ))}
              </select>
              {errors.province ? (
                <p className="error-text" id="onboard-province-error">
                  <CircleAlert size={13} aria-hidden="true" /> {errors.province}
                </p>
              ) : (
                <p className="help" id="onboard-province-help">
                  The province must match a rollout region.
                </p>
              )}
            </div>
          </div>

          {provinceSoon && (
            <div className="notice notice--amber" role="status">
              <EyeOff size={16} aria-hidden="true" />
              <div>
                <strong>{values.province} is coming soon.</strong> The operator will be created as active but hidden
                from riders until you switch the province to Live in Regions.
              </div>
            </div>
          )}

          <div className="field">
            <label className="label" htmlFor="onboard-area">
              Operating area <span className="admin-req" aria-hidden="true">*</span>
            </label>
            <input
              id="onboard-area"
              className="input"
              value={values.operating_area}
              onChange={(event) => setField("operating_area", event.target.value)}
              placeholder="e.g. Polokwane & Capricorn"
              maxLength={70}
              autoComplete="off"
              aria-required="true"
              aria-invalid={errors.operating_area ? true : undefined}
              aria-describedby={errors.operating_area ? "onboard-area-error" : undefined}
            />
            {errors.operating_area && (
              <p className="error-text" id="onboard-area-error">
                <CircleAlert size={13} aria-hidden="true" /> {errors.operating_area}
              </p>
            )}
          </div>

          <div className="field">
            <label className="label" htmlFor="onboard-color">
              Brand colour <span className="admin-req" aria-hidden="true">*</span>
            </label>
            <div className="admin-colorfield">
              <div className="admin-swatches" role="group" aria-label="Brand colour presets">
                {OPERATOR_SWATCHES.map((swatch) => {
                  const active = values.color.trim().toLowerCase() === swatch.value.toLowerCase();
                  return (
                    <button
                      key={swatch.value}
                      type="button"
                      className={`admin-swatch ${active ? "is-active" : ""}`.trim()}
                      style={{ background: swatch.value }}
                      onClick={() => setField("color", swatch.value)}
                      aria-label={`${swatch.name} ${swatch.value}`}
                      aria-pressed={active}
                      title={`${swatch.name} ${swatch.value}`}
                    >
                      {active && <Check size={15} aria-hidden="true" />}
                    </button>
                  );
                })}
              </div>
              <div className="admin-colorrow">
                <span className="admin-colorpreview" aria-hidden="true">
                  <OperatorTile name={values.name.trim() || "New operator"} color={previewColor} size="md" />
                </span>
                <input
                  id="onboard-color"
                  className="input admin-colorinput mono"
                  value={values.color}
                  onChange={(event) => setField("color", event.target.value)}
                  placeholder="#0E6B4F"
                  maxLength={7}
                  autoComplete="off"
                  spellCheck={false}
                  aria-label="Brand colour hex code"
                  aria-invalid={errors.color ? true : undefined}
                  aria-describedby={errors.color ? "onboard-color-error" : "onboard-color-help"}
                />
              </div>
            </div>
            {errors.color ? (
              <p className="error-text" id="onboard-color-error">
                <CircleAlert size={13} aria-hidden="true" /> {errors.color}
              </p>
            ) : (
              <p className="help" id="onboard-color-help">
                Pick a preset or enter a hex code like #0E6B4F. Used for the operator&apos;s tiles and routes.
              </p>
            )}
          </div>

          <div className="admin-formgrid">
            <div className="field">
              <label className="label" htmlFor="onboard-since">
                Year started
              </label>
              <input
                id="onboard-since"
                className="input"
                type="number"
                inputMode="numeric"
                min={1990}
                max={year}
                step={1}
                value={values.since}
                onChange={(event) => setField("since", event.target.value)}
                aria-invalid={errors.since ? true : undefined}
                aria-describedby={errors.since ? "onboard-since-error" : "onboard-since-help"}
              />
              {errors.since ? (
                <p className="error-text" id="onboard-since-error">
                  <CircleAlert size={13} aria-hidden="true" /> {errors.since}
                </p>
              ) : (
                <p className="help" id="onboard-since-help">
                  Shown as “Since {values.since || year}” on the operator profile. Demo data.
                </p>
              )}
            </div>
            <div className="field">
              <label className="label" htmlFor="onboard-rating">
                Demo rating
              </label>
              <input
                id="onboard-rating"
                className="input"
                type="number"
                inputMode="decimal"
                min={0}
                max={5}
                step={0.1}
                value={values.rating}
                onChange={(event) => setField("rating", event.target.value)}
                aria-invalid={errors.rating ? true : undefined}
                aria-describedby={errors.rating ? "onboard-rating-error" : "onboard-rating-help"}
              />
              {errors.rating ? (
                <p className="error-text" id="onboard-rating-error">
                  <CircleAlert size={13} aria-hidden="true" /> {errors.rating}
                </p>
              ) : (
                <p className="help" id="onboard-rating-help">
                  0–5. Always labelled “Demo rating” in the app.
                </p>
              )}
            </div>
          </div>

          <div className="field">
            <div className="admin-labelrow">
              <label className="label" htmlFor="onboard-description">
                Description <span className="admin-req" aria-hidden="true">*</span>
              </label>
              <span className={`admin-counter ${values.description.length > 300 || (values.description.length > 0 && values.description.trim().length < 10) ? "is-warn" : ""}`.trim()} aria-hidden="true">
                {values.description.length}/300
              </span>
            </div>
            <textarea
              id="onboard-description"
              className="input admin-textarea"
              rows={3}
              value={values.description}
              onChange={(event) => setField("description", event.target.value)}
              placeholder="A sentence or two about the company, its routes and who it serves."
              maxLength={300}
              aria-required="true"
              aria-invalid={errors.description ? true : undefined}
              aria-describedby={errors.description ? "onboard-description-error" : "onboard-description-help"}
            />
            {errors.description ? (
              <p className="error-text" id="onboard-description-error">
                <CircleAlert size={13} aria-hidden="true" /> {errors.description}
              </p>
            ) : (
              <p className="help" id="onboard-description-help">
                10–300 characters. Shown on the operator&apos;s public profile.
              </p>
            )}
          </div>

          <div className="field">
            <label className="label" htmlFor="onboard-starter">
              Starter network
            </label>
            <select
              id="onboard-starter"
              className="input select"
              value={values.starter_network}
              onChange={(event) => setField("starter_network", event.target.value as StarterValue)}
              aria-describedby="onboard-starter-help"
            >
              {STARTERS.map((item) => (
                <option key={item.value || "scratch"} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
            <div className="admin-starter" aria-live="polite">
              <span className="admin-starter__icon" aria-hidden="true">
                {values.starter_network ? <Sparkles size={15} /> : <Info size={15} />}
              </span>
              <div>
                <p className="admin-starter__blurb">{starter.blurb}</p>
                <p className="help" id="onboard-starter-help">
                  Starter networks are demo copies of routes, buses and drivers so you can show a new company live
                  immediately. Replace them with the company&apos;s real network before launch.
                </p>
              </div>
            </div>
          </div>

          <div className="admin-formfoot">
            <KeyRound size={14} aria-hidden="true" />
            <span>An access code is generated automatically and shown after onboarding.</span>
          </div>
        </form>
      )}
    </AdminModal>
  );
}
