import { useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import { AlertCircle, UserPlus } from "lucide-react";
import { Button } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { isAuthError } from "../../lib/auth";
import type { DriverAdmin, OperatorFleetRow } from "../../lib/types";
import OpModal from "./OpModal";

const NAME_MIN = 2;
const NAME_MAX = 60;
const BIO_MAX = 160;
const LANG_MAX = 20;
const LANG_COUNT = 5;

interface Errors {
  name?: string;
  years?: string;
  languages?: string;
  bio?: string;
  trip?: string;
}

/**
 * "Add driver" dialog: name, years of experience, languages, optional bio and
 * optional first trip assignment. The API generates the unique 6-digit code.
 */
export default function AddDriverModal({
  operatorName,
  fleet,
  onClose,
  onCreated,
  onAuthLost,
}: {
  operatorName: string;
  fleet: OperatorFleetRow[];
  onClose: () => void;
  onCreated: (driver: DriverAdmin) => void | Promise<void>;
  onAuthLost: (caught?: unknown) => void;
}) {
  const uid = useId();
  const [name, setName] = useState("");
  const [years, setYears] = useState("0");
  const [languages, setLanguages] = useState("English");
  const [bio, setBio] = useState("");
  const [tripId, setTripId] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const nameRef = useRef<HTMLInputElement>(null);
  const yearsRef = useRef<HTMLInputElement>(null);
  const langsRef = useRef<HTMLInputElement>(null);
  const bioRef = useRef<HTMLTextAreaElement>(null);
  const tripRef = useRef<HTMLSelectElement>(null);

  function clearError(key: keyof Errors) {
    setErrors((previous) => (previous[key] ? { ...previous, [key]: undefined } : previous));
    if (apiError) setApiError(null);
  }

  function parsedLanguages(): string[] {
    const raw = languages
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);
    const seen = new Map<string, string>();
    for (const item of raw) {
      if (!seen.has(item.toLowerCase())) seen.set(item.toLowerCase(), item);
    }
    return Array.from(seen.values());
  }

  function validate(): Errors {
    const next: Errors = {};
    const cleanName = name.trim();
    if (!cleanName) next.name = "Add the driver's full name.";
    else if (cleanName.length < NAME_MIN) next.name = `The name needs at least ${NAME_MIN} characters.`;
    else if (cleanName.length > NAME_MAX) next.name = `Keep the name to ${NAME_MAX} characters or fewer.`;

    const yearsNumber = Number(years);
    if (years.trim() === "" || !Number.isInteger(yearsNumber) || yearsNumber < 0 || yearsNumber > 50) {
      next.years = "Enter whole years of experience between 0 and 50.";
    }

    const langs = parsedLanguages();
    if (langs.length === 0) next.languages = "Add at least one language — for example English, Sepedi.";
    else if (langs.length > LANG_COUNT) next.languages = `Add up to ${LANG_COUNT} languages.`;
    else if (langs.some((lang) => lang.length < 2 || lang.length > LANG_MAX)) {
      next.languages = `Each language should be 2–${LANG_MAX} characters, separated by commas.`;
    }

    if (bio.trim().length > BIO_MAX) next.bio = `Keep the bio to ${BIO_MAX} characters or fewer.`;
    if (tripId && !fleet.some((row) => row.trip_id === tripId)) next.trip = "Choose a trip from this operator's fleet.";
    return next;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    const next = validate();
    setErrors(next);
    setApiError(null);
    if (next.name || next.years || next.languages || next.bio || next.trip) {
      if (next.name) nameRef.current?.focus();
      else if (next.years) yearsRef.current?.focus();
      else if (next.languages) langsRef.current?.focus();
      else if (next.bio) bioRef.current?.focus();
      else if (next.trip) tripRef.current?.focus();
      return;
    }

    setSubmitting(true);
    try {
      const cleanBio = bio.trim();
      const response = await api.createDriver({
        name: name.trim(),
        experience_years: Number(years),
        languages: parsedLanguages(),
        ...(cleanBio ? { bio: cleanBio } : {}),
        trip_id: tripId || null,
      });
      await onCreated(response.driver);
    } catch (caught) {
      if (isAuthError(caught as ApiError)) {
        onAuthLost(caught);
        return;
      }
      setApiError(
        caught instanceof ApiError ? caught.message : "We couldn't add the driver. Check your connection and try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <OpModal
      open
      title="Add a driver"
      subtitle={`Drivers belong to ${operatorName} and sign in with a 6-digit code. A unique code is generated for you.`}
      icon={<UserPlus size={18} />}
      busy={submitting}
      onClose={onClose}
    >
      <form className="op-driverform" onSubmit={handleSubmit} noValidate aria-busy={submitting || undefined}>
        <div className="op-field">
          <label className="label" htmlFor={`${uid}-name`}>
            Full name
          </label>
          <input
            id={`${uid}-name`}
            ref={nameRef}
            data-autofocus
            className="input"
            type="text"
            value={name}
            maxLength={NAME_MAX}
            placeholder="e.g. Lerato Sithole"
            autoComplete="off"
            disabled={submitting}
            onChange={(event) => {
              setName(event.target.value);
              clearError("name");
            }}
            aria-required="true"
            aria-invalid={errors.name ? true : undefined}
            aria-describedby={errors.name ? `${uid}-name-error` : undefined}
          />
          {errors.name && (
            <p className="op-field__error" id={`${uid}-name-error`}>
              <AlertCircle size={13} aria-hidden="true" /> {errors.name}
            </p>
          )}
        </div>

        <div className="op-formrow">
          <div className="op-field">
            <label className="label" htmlFor={`${uid}-years`}>
              Years of experience
            </label>
            <input
              id={`${uid}-years`}
              ref={yearsRef}
              className="input"
              type="number"
              inputMode="numeric"
              min={0}
              max={50}
              step={1}
              value={years}
              disabled={submitting}
              onChange={(event) => {
                setYears(event.target.value);
                clearError("years");
              }}
              aria-required="true"
              aria-invalid={errors.years ? true : undefined}
              aria-describedby={`${uid}-years-hint${errors.years ? ` ${uid}-years-error` : ""}`}
            />
            <p className="op-field__hint" id={`${uid}-years-hint`}>
              0–50 whole years.
            </p>
            {errors.years && (
              <p className="op-field__error" id={`${uid}-years-error`}>
                <AlertCircle size={13} aria-hidden="true" /> {errors.years}
              </p>
            )}
          </div>

          <div className="op-field">
            <label className="label" htmlFor={`${uid}-trip`}>
              Assign to trip <span className="op-optional">(optional)</span>
            </label>
            <select
              id={`${uid}-trip`}
              ref={tripRef}
              className="input select op-select"
              value={tripId}
              disabled={submitting}
              onChange={(event) => {
                setTripId(event.target.value);
                clearError("trip");
              }}
              aria-invalid={errors.trip ? true : undefined}
              aria-describedby={`${uid}-trip-hint${errors.trip ? ` ${uid}-trip-error` : ""}`}
            >
              <option value="">No trip yet — unassigned</option>
              {fleet.map((row) => (
                <option key={row.trip_id} value={row.trip_id}>
                  {row.route_code} · {row.bus_label} — {row.driver_name === "Unassigned" ? "unassigned" : row.driver_name}
                </option>
              ))}
            </select>
            <p className="op-field__hint" id={`${uid}-trip-hint`}>
              Assigning replaces that bus's current driver. You can change this any time.
            </p>
            {errors.trip && (
              <p className="op-field__error" id={`${uid}-trip-error`}>
                <AlertCircle size={13} aria-hidden="true" /> {errors.trip}
              </p>
            )}
          </div>
        </div>

        <div className="op-field">
          <label className="label" htmlFor={`${uid}-langs`}>
            Languages
          </label>
          <input
            id={`${uid}-langs`}
            ref={langsRef}
            className="input"
            type="text"
            value={languages}
            placeholder="English, Sepedi"
            autoComplete="off"
            disabled={submitting}
            onChange={(event) => {
              setLanguages(event.target.value);
              clearError("languages");
            }}
            aria-required="true"
            aria-invalid={errors.languages ? true : undefined}
            aria-describedby={`${uid}-langs-hint${errors.languages ? ` ${uid}-langs-error` : ""}`}
          />
          <p className="op-field__hint" id={`${uid}-langs-hint`}>
            Separate with commas. Up to {LANG_COUNT} languages, 2–{LANG_MAX} characters each. Shown on the driver's public
            profile.
          </p>
          {errors.languages && (
            <p className="op-field__error" id={`${uid}-langs-error`}>
              <AlertCircle size={13} aria-hidden="true" /> {errors.languages}
            </p>
          )}
        </div>

        <div className="op-field">
          <div className="op-field__labelrow">
            <label className="label" htmlFor={`${uid}-bio`}>
              Short bio <span className="op-optional">(optional)</span>
            </label>
            <span className="op-counter mono" aria-hidden="true">
              {bio.length}/{BIO_MAX}
            </span>
          </div>
          <textarea
            id={`${uid}-bio`}
            ref={bioRef}
            className="input op-textarea"
            rows={3}
            value={bio}
            maxLength={BIO_MAX}
            placeholder="A line riders might see on the driver's public profile."
            disabled={submitting}
            onChange={(event) => {
              setBio(event.target.value);
              clearError("bio");
            }}
            aria-invalid={errors.bio ? true : undefined}
            aria-describedby={`${uid}-bio-hint${errors.bio ? ` ${uid}-bio-error` : ""}`}
          />
          <p className="op-field__hint" id={`${uid}-bio-hint`}>
            Fictional demo profile copy — no phone numbers or personal contact details.
          </p>
          {errors.bio && (
            <p className="op-field__error" id={`${uid}-bio-error`}>
              <AlertCircle size={13} aria-hidden="true" /> {errors.bio}
            </p>
          )}
        </div>

        {apiError && (
          <div className="op-formerror" role="alert">
            <AlertCircle size={16} aria-hidden="true" />
            <div>
              <strong>Couldn't add the driver.</strong>
              <span>{apiError}</span>
            </div>
          </div>
        )}

        <div className="op-compose__actions">
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" loading={submitting} icon={<UserPlus size={15} aria-hidden="true" />}>
            {submitting ? "Adding driver…" : "Add driver"}
          </Button>
        </div>
        <p className="op-compose__foot">
          A unique 6-digit access code is generated automatically. Share it with the driver so they can sign in at{" "}
          <strong>/driver</strong>.
        </p>
      </form>
    </OpModal>
  );
}
