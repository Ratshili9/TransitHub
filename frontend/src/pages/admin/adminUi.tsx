/**
 * Platform owner console — shared UI primitives (all styles live under .admin-*).
 * AdminModal is a self-contained accessible dialog: portal, focus trap, initial
 * focus, Escape/backdrop close (blocked while busy), scroll lock, focus restore.
 */
import { useEffect, useId, useRef, useState } from "react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  CheckCircle2,
  CircleAlert,
  Clock,
  Copy,
  Flag,
  Gauge,
  Info,
  MapPinOff,
  MessagesSquare,
  PauseCircle,
  Route as RouteIcon,
  ShieldAlert,
  ShieldCheck,
  TriangleAlert,
  Wrench,
  X,
  Clock as ClockIcon,
  EyeOff,
} from "lucide-react";
import { Badge, Button } from "../../components/ui";
import type { BadgeTone } from "../../components/ui";
import type { Ad, AdminOperatorSummary, Report, ReportCategory, ServiceAlert } from "../../lib/types";
import {
  adStatusInfo,
  initialsOf,
  operatorStatusInfo,
  reportCategoryInfo,
} from "./adminMeta";

/* ------------------------------------------------------------------ */
/* Modal                                                               */
/* ------------------------------------------------------------------ */
const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export interface AdminModalProps {
  open?: boolean;
  title: string;
  subtitle?: string;
  icon?: ReactNode;
  size?: "sm" | "md" | "lg" | "xl";
  /** While busy, Escape / backdrop / close are ignored so a request is never orphaned. */
  busy?: boolean;
  /** Changing this re-runs the initial-focus step (e.g. form -> success panel). */
  focusKey?: string | number;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
}

export function AdminModal({
  open = true,
  title,
  subtitle,
  icon,
  size = "md",
  busy = false,
  focusKey = 0,
  onClose,
  children,
  footer,
}: AdminModalProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const previousFocus = useRef<HTMLElement | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  const busyRef = useRef(busy);
  busyRef.current = busy;
  const titleId = useId();
  const subId = useId();

  // Lock scroll and remember what had focus; restore only when the dialog closes.
  useEffect(() => {
    if (!open) return;
    previousFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previousOverflow;
      const target = previousFocus.current;
      if (target && document.contains(target)) {
        window.setTimeout(() => target.focus?.(), 0);
      }
    };
  }, [open]);

  // Trap Tab, handle Escape and focus the preferred control.
  useEffect(() => {
    if (!open) return;
    const panel = panelRef.current;
    const focusTimer = window.setTimeout(() => {
      if (!panel) return;
      // Each focus step (e.g. form -> success panel) starts at the top of the scrollable body.
      const body = panel.querySelector<HTMLElement>(".admin-modal__body");
      if (body) body.scrollTop = 0;
      const preferred = panel.querySelector<HTMLElement>("[data-autofocus]");
      const first = preferred ?? panel.querySelector<HTMLElement>(FOCUSABLE);
      (first ?? panel).focus();
    }, 40);

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        if (busyRef.current) return;
        event.preventDefault();
        onCloseRef.current();
        return;
      }
      if (event.key !== "Tab" || !panel) return;
      const items = Array.from(panel.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
        (element) => element.getClientRects().length > 0 && element.getAttribute("aria-hidden") !== "true"
      );
      if (items.length === 0) {
        event.preventDefault();
        panel.focus();
        return;
      }
      const first = items[0];
      const last = items[items.length - 1];
      const active = document.activeElement;
      if (event.shiftKey) {
        if (active === first || !panel.contains(active)) {
          event.preventDefault();
          last.focus();
        }
      } else if (active === last || !panel.contains(active)) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", onKeyDown, true);
    return () => {
      window.clearTimeout(focusTimer);
      document.removeEventListener("keydown", onKeyDown, true);
    };
  }, [open, focusKey]);

  if (!open) return null;

  return createPortal(
    <div
      className="admin-modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !busyRef.current) onCloseRef.current();
      }}
    >
      <div
        className={`admin-modal admin-modal--${size}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={subtitle ? subId : undefined}
        ref={panelRef}
        tabIndex={-1}
      >
        <div className="admin-modal__head">
          <div className="admin-modal__heading">
            {icon && (
              <span className="admin-modal__icon" aria-hidden="true">
                {icon}
              </span>
            )}
            <div className="admin-modal__titles">
              <h2 className="admin-modal__title" id={titleId}>
                {title}
              </h2>
              {subtitle && (
                <p className="admin-modal__sub" id={subId}>
                  {subtitle}
                </p>
              )}
            </div>
          </div>
          <button
            type="button"
            className="admin-iconbtn admin-modal__close"
            onClick={onClose}
            disabled={busy}
            aria-label="Close dialog"
          >
            <X size={19} aria-hidden="true" />
          </button>
        </div>
        <div className="admin-modal__body">{children}</div>
        {footer && <div className="admin-modal__foot">{footer}</div>}
      </div>
    </div>,
    document.body
  );
}

/* ------------------------------------------------------------------ */
/* Confirmation dialog                                                 */
/* ------------------------------------------------------------------ */
export interface ConfirmDialogProps {
  title: string;
  message: ReactNode;
  confirmLabel: string;
  cancelLabel?: string;
  tone?: "danger" | "primary" | "amber";
  icon?: ReactNode;
  busy?: boolean;
  error?: string | null;
  onCancel: () => void;
  onConfirm: () => void;
  children?: ReactNode;
}

export function ConfirmDialog({
  title,
  message,
  confirmLabel,
  cancelLabel = "Cancel",
  tone = "primary",
  icon,
  busy = false,
  error,
  onCancel,
  onConfirm,
  children,
}: ConfirmDialogProps) {
  const safeByDefault = tone !== "primary";
  return (
    <AdminModal
      open
      title={title}
      icon={icon}
      size="sm"
      busy={busy}
      onClose={onCancel}
      footer={
        <div className="admin-modal__actions">
          <Button
            variant="secondary"
            onClick={onCancel}
            disabled={busy}
            data-autofocus={safeByDefault ? "" : undefined}
          >
            {cancelLabel}
          </Button>
          <Button
            variant={tone === "danger" ? "danger" : tone === "amber" ? "amber" : "primary"}
            onClick={onConfirm}
            loading={busy}
            data-autofocus={safeByDefault ? undefined : ""}
          >
            {confirmLabel}
          </Button>
        </div>
      }
    >
      <div className="admin-confirm">
        <p className="admin-confirm__msg">{message}</p>
        {children}
        {error && (
          <div className="notice notice--danger admin-formalert" role="alert">
            <CircleAlert size={16} aria-hidden="true" />
            <div>{error}</div>
          </div>
        )}
      </div>
    </AdminModal>
  );
}

/* ------------------------------------------------------------------ */
/* Clipboard + copy button                                             */
/* ------------------------------------------------------------------ */
export async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    /* fall through to the legacy path */
  }
  try {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.top = "-1000px";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(area);
    return ok;
  } catch {
    return false;
  }
}

export function CopyCodeButton({
  code,
  name,
  showToast,
  compact = false,
  className = "",
  label = "Copy access code",
}: {
  code: string;
  name: string;
  showToast?: (message: string, tone?: "success" | "error") => void;
  compact?: boolean;
  className?: string;
  label?: string;
}) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<number | null>(null);
  useEffect(
    () => () => {
      if (timer.current) window.clearTimeout(timer.current);
    },
    []
  );

  const handleCopy = async () => {
    const ok = await copyText(code);
    if (ok) {
      setCopied(true);
      showToast?.(`Access code copied for ${name}.`);
      if (timer.current) window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => setCopied(false), 2200);
    } else {
      showToast?.("Couldn't copy automatically — select the code and copy it manually.", "error");
    }
  };

  return (
    <button
      type="button"
      className={`admin-copybtn ${compact ? "admin-copybtn--compact" : ""} ${copied ? "is-copied" : ""} ${className}`.trim()}
      onClick={() => void handleCopy()}
      aria-label={copied ? `Copied access code for ${name}` : `${label} for ${name}`}
      title={copied ? "Copied" : label}
    >
      {copied ? <Check size={15} aria-hidden="true" /> : <Copy size={15} aria-hidden="true" />}
      {!compact && <span>{copied ? "Copied" : "Copy code"}</span>}
      <span className="sr-only" role="status" aria-live="polite">
        {copied ? "Copied to clipboard" : ""}
      </span>
    </button>
  );
}

/* ------------------------------------------------------------------ */
/* Operator bits                                                       */
/* ------------------------------------------------------------------ */
function readableOn(hex: string): string {
  const match = /^#?([0-9a-f]{6})$/i.exec((hex || "").trim());
  if (!match) return "#ffffff";
  const value = parseInt(match[1], 16);
  const r = (value >> 16) & 255;
  const g = (value >> 8) & 255;
  const b = value & 255;
  const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  return luminance > 0.64 ? "var(--ink)" : "#ffffff";
}

export function OperatorTile({
  name,
  color,
  size = "md",
}: {
  name: string;
  color: string;
  size?: "sm" | "md" | "lg";
}) {
  const valid = /^#[0-9a-fA-F]{6}$/.test((color || "").trim());
  return (
    <span
      className={`admin-tile admin-tile--${size}`}
      style={{ background: valid ? color : "var(--brand)", color: readableOn(valid ? color : "#0E6B4F") }}
      aria-hidden="true"
    >
      {initialsOf(name)}
    </span>
  );
}

export function OperatorStatusBadge({
  operator,
  showDetail = false,
}: {
  operator: Pick<AdminOperatorSummary, "status" | "live" | "province">;
  showDetail?: boolean;
}) {
  const info = operatorStatusInfo(operator);
  const icon =
    info.label === "Suspended" ? (
      <ShieldAlert aria-hidden="true" />
    ) : info.label === "Hidden" ? (
      <EyeOff aria-hidden="true" />
    ) : undefined;
  return (
    <Badge tone={info.tone} dot={info.label === "Live"} icon={icon} title={info.detail}>
      {info.label}
    </Badge>
  );
}

/* ------------------------------------------------------------------ */
/* Ads + reports + alerts bits                                         */
/* ------------------------------------------------------------------ */
export function AdStatusBadge({ ad, now, showDetail = false }: { ad: Ad; now: number; showDetail?: boolean }) {
  const info = adStatusInfo(ad, now);
  return (
    <Badge tone={info.tone} dot title={showDetail ? info.detail : undefined}>
      {info.label}
    </Badge>
  );
}

export function categoryIcon(category: ReportCategory | string | null | undefined, size = 16): ReactNode {
  switch (category) {
    case "reckless_driving":
      return <Gauge size={size} aria-hidden="true" />;
    case "rude_behaviour":
      return <MessagesSquare size={size} aria-hidden="true" />;
    case "unsafe_vehicle":
      return <Wrench size={size} aria-hidden="true" />;
    case "missed_stop":
      return <MapPinOff size={size} aria-hidden="true" />;
    default:
      return <Flag size={size} aria-hidden="true" />;
  }
}

export function ReportStatusBadge({ report }: { report: Pick<Report, "status"> }) {
  return report.status === "open" ? (
    <Badge tone="amber" dot>
      Open
    </Badge>
  ) : (
    <Badge tone="green" icon={<CheckCircle2 aria-hidden="true" />}>
      Resolved
    </Badge>
  );
}

export function ReportCategoryChip({ category }: { category: ReportCategory | string | null | undefined }) {
  const info = reportCategoryInfo(category);
  return (
    <span className={`admin-cat admin-cat--${info.tone}`}>
      {categoryIcon(category, 14)}
      <span>{info.label}</span>
    </span>
  );
}

export function alertTypeIcon(type: ServiceAlert["type"], size = 16): ReactNode {
  switch (type) {
    case "breakdown":
      return <Wrench size={size} aria-hidden="true" />;
    case "accident":
      return <TriangleAlert size={size} aria-hidden="true" />;
    case "delay":
      return <ClockIcon size={size} aria-hidden="true" />;
    case "diversion":
      return <RouteIcon size={size} aria-hidden="true" />;
    default:
      return <Info size={size} aria-hidden="true" />;
  }
}

export function alertTone(severity: ServiceAlert["severity"]): "critical" | "warning" | "info" {
  return severity === "critical" ? "critical" : severity === "info" ? "info" : "warning";
}

/* ------------------------------------------------------------------ */
/* KPI card                                                            */
/* ------------------------------------------------------------------ */
export type KpiTone = "brand" | "info" | "amber" | "violet" | "danger" | "neutral";

export interface KpiCardProps {
  label: string;
  value: string;
  suffix?: string;
  hint: string;
  icon: ReactNode;
  tone?: KpiTone;
  onClick?: () => void;
  linkLabel?: string;
}

export function KpiCard({ label, value, suffix, hint, icon, tone = "brand", onClick, linkLabel }: KpiCardProps) {
  const body = (
    <>
      <div className="admin-kpi__top">
        <span className={`admin-kpi__icon admin-kpi__icon--${tone}`} aria-hidden="true">
          {icon}
        </span>
        {onClick && (
          <span className="admin-kpi__go" aria-hidden="true">
            <ArrowUpRight size={15} />
          </span>
        )}
      </div>
      <div className="admin-kpi__label">{label}</div>
      <div className="admin-kpi__value">
        {value}
        {suffix && <span className="admin-kpi__suffix">{suffix}</span>}
      </div>
      <div className="admin-kpi__hint">{hint}</div>
      {onClick && linkLabel && (
        <span className="admin-kpi__link">
          {linkLabel}
          <ArrowRight size={13} aria-hidden="true" />
        </span>
      )}
    </>
  );
  if (onClick) {
    return (
      <button
        type="button"
        className={`admin-kpi admin-kpi--actionable admin-kpi--${tone}`}
        onClick={onClick}
        aria-label={`${label}: ${value}${suffix ? ` ${suffix}` : ""}. ${hint}${linkLabel ? `. ${linkLabel}` : ""}`}
      >
        {body}
      </button>
    );
  }
  return <div className={`admin-kpi admin-kpi--${tone}`}>{body}</div>;
}

/* ------------------------------------------------------------------ */
/* Small shared bits                                                   */
/* ------------------------------------------------------------------ */
export function AdminDemoNote({ children }: { children: ReactNode }) {
  return (
    <p className="admin-demo-note">
      <Info size={14} aria-hidden="true" />
      <span>{children}</span>
    </p>
  );
}

export function AdminSecret({ code, name, showToast }: { code: string; name: string; showToast?: (message: string, tone?: "success" | "error") => void }) {
  return (
    <div className="admin-secret">
      <span className="admin-secret__label" id="admin-secret-label">
        <ShieldCheck size={13} aria-hidden="true" /> Company access code
      </span>
      <div className="admin-secret__row">
        <code className="admin-secret__code mono" aria-labelledby="admin-secret-label">
          {code}
        </code>
        <CopyCodeButton code={code} name={name} showToast={showToast} label="Copy access code" />
      </div>
    </div>
  );
}

export function HiddenNote({ children }: { children: ReactNode }) {
  return (
    <div className="notice notice--amber admin-hiddennote" role="status">
      <EyeOff size={16} aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}

export const ADMIN_STATUS_DOT: Record<"live" | "soon", ReactNode> = {
  live: <CheckCircle2 size={12} aria-hidden="true" />,
  soon: <Clock size={12} aria-hidden="true" />,
};

export type { BadgeTone, AdminOperatorSummary };
