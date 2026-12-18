import { useEffect } from "react";
import type { ButtonHTMLAttributes, CSSProperties, ReactNode } from "react";
import { createPortal } from "react-dom";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  Bus,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  CircleHelp,
  CircleX,
  Clock,
  Info,
  RefreshCw,
  Route as RouteIcon,
  TriangleAlert,
  Wrench,
  X,
} from "lucide-react";
import type { Crowding, ServiceAlert } from "../lib/types";
import { crowdingInfo } from "../lib/format";

/* ------------------------------------------------------------------ */
/* Logo                                                                */
/* ------------------------------------------------------------------ */
export function Logo({
  size = 36,
  light = false,
  withWordmark = true,
  to = "/",
  className = "",
}: {
  size?: number;
  light?: boolean;
  withWordmark?: boolean;
  to?: string | null;
  className?: string;
}) {
  const mark = (
    <span className="logo__mark" style={{ width: size, height: size }}>
      {/* v0.2 "Sunrise Route" mark — matches scripts/make_icons.py + favicon.svg */}
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
        <defs>
          <linearGradient id="thLogoGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#107052" />
            <stop offset="1" stopColor="#084533" />
          </linearGradient>
        </defs>
        <rect width="64" height="64" rx="15" fill="url(#thLogoGrad)" />
        <circle cx="43.5" cy="20.5" r="13" fill="#F4B23F" opacity="0.22" />
        <circle cx="43.5" cy="20.5" r="8.6" fill="#F4B23F" />
        <path
          d="M13.5 55.5 C 27 51, 20 39, 31.5 33.5 S 43.5 29.5, 47 27"
          stroke="#F8F5EC"
          strokeWidth="10"
          fill="none"
          strokeLinecap="round"
        />
        <path
          d="M13.5 55.5 C 27 51, 20 39, 31.5 33.5 S 43.5 29.5, 47 27"
          stroke="#C5801C"
          strokeWidth="1.8"
          strokeDasharray="2.6 3"
          fill="none"
          strokeLinecap="round"
        />
        <circle cx="13.5" cy="55.5" r="3.1" fill="#084533" />
        <circle cx="13.5" cy="55.5" r="1.9" fill="#F4B23F" />
      </svg>
    </span>
  );
  const inner = (
    <>
      {mark}
      {withWordmark && (
        <span className="logo__word">
          Transit<span className="logo__hub">Hub</span>
        </span>
      )}
    </>
  );
  const cls = `logo ${light ? "logo--light" : ""} ${className}`.trim();
  if (to) {
    return (
      <Link to={to} className={cls} aria-label="TransitHub home">
        {inner}
      </Link>
    );
  }
  return <span className={cls}>{inner}</span>;
}

/* ------------------------------------------------------------------ */
/* Button                                                              */
/* ------------------------------------------------------------------ */
type ButtonVariant = "primary" | "secondary" | "ghost" | "amber" | "danger" | "danger-soft" | "dark";
type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  full?: boolean;
  loading?: boolean;
  icon?: ReactNode;
  iconRight?: ReactNode;
}

export function Button({
  variant = "primary",
  size = "md",
  full = false,
  loading = false,
  icon,
  iconRight,
  className = "",
  children,
  disabled,
  type = "button",
  ...rest
}: ButtonProps) {
  const cls = ["btn", `btn--${variant}`, size !== "md" ? `btn--${size}` : "", full ? "btn--full" : "", className]
    .filter(Boolean)
    .join(" ");
  return (
    <button type={type} className={cls} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {loading ? <span className="btn__spin" aria-hidden="true" /> : icon}
      {children}
      {!loading && iconRight}
    </button>
  );
}

/* ------------------------------------------------------------------ */
/* Card                                                                */
/* ------------------------------------------------------------------ */
export function Card({
  children,
  className = "",
  tone = "plain",
  pad = "md",
  onClick,
  ariaLabel,
}: {
  children: ReactNode;
  className?: string;
  tone?: "plain" | "brand" | "amber" | "dark";
  pad?: "sm" | "md" | "lg" | "none";
  onClick?: () => void;
  ariaLabel?: string;
}) {
  const cls = [
    "card",
    tone !== "plain" ? `card--${tone}` : "",
    pad === "sm" ? "card--sm" : pad === "lg" ? "card--lg" : pad === "none" ? "card--flush" : "",
    onClick ? "card--interactive" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");
  if (onClick) {
    return (
      <button type="button" className={cls} onClick={onClick} aria-label={ariaLabel}>
        {children}
      </button>
    );
  }
  return <div className={cls}>{children}</div>;
}

/* ------------------------------------------------------------------ */
/* Badge + route badge                                                 */
/* ------------------------------------------------------------------ */
export type BadgeTone = "neutral" | "green" | "amber" | "red" | "blue" | "violet" | "dark";

export function Badge({
  children,
  tone = "neutral",
  icon,
  dot = false,
  outline = false,
  className = "",
  title,
}: {
  children: ReactNode;
  tone?: BadgeTone;
  icon?: ReactNode;
  dot?: boolean;
  outline?: boolean;
  className?: string;
  title?: string;
}) {
  return (
    <span className={`badge badge--${tone} ${outline ? "badge--outline" : ""} ${className}`.trim()} title={title}>
      {dot && <span className="badge__dot" aria-hidden="true" />}
      {icon}
      {children}
    </span>
  );
}

export function RouteBadge({ code, color, className = "" }: { code: string; color: string; className?: string }) {
  return (
    <span className={`code-badge ${className}`.trim()} style={{ background: color }}>
      {code}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Segmented control                                                   */
/* ------------------------------------------------------------------ */
export interface SegOption<T extends string> {
  value: T;
  label: string;
  icon?: ReactNode;
}

export function SegmentedControl<T extends string>({
  options,
  value,
  onChange,
  ariaLabel,
  className = "",
}: {
  options: SegOption<T>[];
  value: T;
  onChange: (value: T) => void;
  ariaLabel: string;
  className?: string;
}) {
  return (
    <div className={`segmented ${className}`.trim()} role="group" aria-label={ariaLabel}>
      {options.map((opt) => (
        <button
          key={opt.value}
          type="button"
          className="segmented__btn"
          aria-pressed={value === opt.value}
          onClick={() => onChange(opt.value)}
        >
          {opt.icon}
          {opt.label}
        </button>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Sheet / dialog                                                      */
/* ------------------------------------------------------------------ */
export function Sheet({
  open,
  onClose,
  title,
  children,
  footer,
}: {
  open: boolean;
  onClose: () => void;
  title?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
    };
  }, [open, onClose]);

  if (!open) return null;
  return createPortal(
    <div
      className="sheet-backdrop"
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="sheet" role="dialog" aria-modal="true" aria-label={title || "Dialog"}>
        <div className="sheet__grip" aria-hidden="true" />
        <div className="sheet__head">
          {title ? <h2 className="sheet__title">{title}</h2> : <span />}
          <button type="button" className="icon-btn icon-btn--ghost" onClick={onClose} aria-label="Close">
            <X size={19} />
          </button>
        </div>
        {children}
        {footer && <div className="sheet__footer">{footer}</div>}
      </div>
    </div>,
    document.body
  );
}

/* ------------------------------------------------------------------ */
/* Loading / empty / error                                             */
/* ------------------------------------------------------------------ */
export function Spinner({ size = 22 }: { size?: number }) {
  return <span className="spinner" style={{ width: size, height: size }} role="status" aria-label="Loading" />;
}

export function Skeleton({
  width = "100%",
  height = 16,
  radius,
  className = "",
}: {
  width?: number | string;
  height?: number | string;
  radius?: number | string;
  className?: string;
}) {
  return <span className={`skeleton ${className}`.trim()} style={{ width, height, borderRadius: radius }} aria-hidden="true" />;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="state">
      <div className="state__icon">{icon ?? <Bus size={24} />}</div>
      <div className="state__title">{title}</div>
      {description && <div className="state__desc">{description}</div>}
      {action && <div className="state__action">{action}</div>}
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
  title = "Something went wrong",
}: {
  message: string;
  onRetry?: () => void;
  title?: string;
}) {
  return (
    <div className="state" role="alert">
      <div className="state__icon state__icon--error">
        <CircleAlert size={24} />
      </div>
      <div className="state__title">{title}</div>
      <div className="state__desc">{message}</div>
      {onRetry && (
        <div className="state__action">
          <Button variant="secondary" size="sm" icon={<RefreshCw size={14} />} onClick={onRetry}>
            Try again
          </Button>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Small data helpers                                                  */
/* ------------------------------------------------------------------ */
export function Stat({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="stat">
      <div className="stat__label row" style={{ gap: 5 }}>
        {icon}
        {label}
      </div>
      <div className="stat__value">{value}</div>
      {hint && <div className="stat__hint">{hint}</div>}
    </div>
  );
}

export function CrowdingPill({
  crowding,
  occupancyPercent,
  className = "",
  withIcon = true,
}: {
  crowding: Crowding | null | undefined;
  occupancyPercent?: number | null;
  className?: string;
  withIcon?: boolean;
}) {
  const info = crowdingInfo(crowding, occupancyPercent);
  const icon =
    info.tone === "green" ? (
      <CircleCheck aria-hidden="true" />
    ) : info.tone === "red" ? (
      <CircleX aria-hidden="true" />
    ) : info.tone === "amber" ? (
      <CircleAlert aria-hidden="true" />
    ) : (
      <CircleHelp aria-hidden="true" />
    );
  return (
    <span className={`crowd-pill crowd-pill--${info.tone} ${className}`.trim()} title={info.detail}>
      {withIcon && icon}
      {info.label}
    </span>
  );
}

export function LiveDot({ onDark = false }: { onDark?: boolean }) {
  return <span className={`live-dot ${onDark ? "live-dot--on-dark" : ""}`.trim()} aria-hidden="true" />;
}

/* ------------------------------------------------------------------ */
/* Alerts                                                              */
/* ------------------------------------------------------------------ */
function alertIcon(type: ServiceAlert["type"]) {
  switch (type) {
    case "breakdown":
      return <Wrench size={16} />;
    case "accident":
      return <TriangleAlert size={16} />;
    case "delay":
      return <Clock size={16} />;
    case "diversion":
      return <RouteIcon size={16} />;
    default:
      return <Info size={16} />;
  }
}

export function AlertBanner({
  alert,
  compact = false,
  onClick,
  className = "",
}: {
  alert: ServiceAlert;
  compact?: boolean;
  onClick?: () => void;
  className?: string;
}) {
  const tone = alert.severity === "critical" ? "critical" : alert.severity === "info" ? "info" : "warning";
  const cls = ["alert-banner", `alert-banner--${tone === "critical" ? "critical" : tone === "info" ? "info" : ""}`.trim(), className]
    .filter(Boolean)
    .join(" ");
  if (compact) {
    const inner = (
      <>
        {alertIcon(alert.type)}
        <span className="alert-banner__text">
          {alert.route_code ? `${alert.route_code} · ` : ""}
          {alert.title}
        </span>
        {onClick && <ChevronRight size={15} style={{ flex: "none" }} />}
      </>
    );
    if (onClick) {
      return (
        <button type="button" className={cls} onClick={onClick} aria-label={`Service alert: ${alert.title}`}>
          {inner}
        </button>
      );
    }
    return <div className={cls}>{inner}</div>;
  }
  return (
    <div className={`alert-row alert-row--${tone === "critical" ? "critical" : tone === "info" ? "info" : "warning"}`} role="status">
      <div className="alert-row__icon">{alertIcon(alert.type)}</div>
      <div className="grow">
        <div className="alert-row__title">{alert.title}</div>
        <div className="alert-row__msg">{alert.message}</div>
        <div className="alert-row__meta">
          {alert.route_code && <span className="badge badge--outline">{alert.route_code}</span>}
          {alert.operator_name && <span>{alert.operator_name}</span>}
          {alert.source === "driver" ? <span>· Driver report</span> : <span>· Operator update</span>}
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Navigation helpers                                                  */
/* ------------------------------------------------------------------ */
export function BackButton({
  to,
  fallback = "/",
  label = "Go back",
  plain = false,
}: {
  to?: string;
  fallback?: string;
  label?: string;
  plain?: boolean;
}) {
  const navigate = useNavigate();
  const cls = `back-btn ${plain ? "back-btn--plain" : ""}`.trim();
  if (to) {
    return (
      <Link to={to} className={cls} aria-label={label}>
        <ArrowLeft size={19} />
      </Link>
    );
  }
  return (
    <button
      type="button"
      className={cls}
      aria-label={label}
      onClick={() => {
        if (window.history.length > 1) navigate(-1);
        else navigate(fallback);
      }}
    >
      <ArrowLeft size={19} />
    </button>
  );
}

export function Toast({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <div className="toast" role="status" aria-live="polite">
      {message}
    </div>
  );
}

/** Tiny inline style helper for dynamic widths etc. */
export function pctStyle(percent: number, extra?: CSSProperties): CSSProperties {
  const p = Math.max(0, Math.min(100, Math.round(percent)));
  return { width: `${p}%`, ...extra };
}
