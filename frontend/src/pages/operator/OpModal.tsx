import { useEffect, useId, useRef } from "react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";

export interface OpModalProps {
  open: boolean;
  title: string;
  subtitle?: string;
  icon?: ReactNode;
  /** While busy (publishing), Escape / backdrop / close are ignored so a request is never orphaned. */
  busy?: boolean;
  onClose: () => void;
  children: ReactNode;
}

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Accessible operator dialog: portal to body, focus trap, initial focus on
 * [data-autofocus] (falls back to the first control), Escape + backdrop close,
 * scroll lock, and focus restored to the trigger on close.
 */
export default function OpModal({ open, title, subtitle, icon, busy = false, onClose, children }: OpModalProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  const busyRef = useRef(busy);
  busyRef.current = busy;
  const titleId = useId();
  const subId = useId();

  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const panel = panelRef.current;
    const focusTimer = window.setTimeout(() => {
      if (!panel) return;
      const preferred = panel.querySelector<HTMLElement>("[data-autofocus]");
      const first = preferred ?? panel.querySelector<HTMLElement>(FOCUSABLE);
      first?.focus();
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
      document.body.style.overflow = previousOverflow;
      previous?.focus?.();
    };
  }, [open]);

  if (!open) return null;

  return createPortal(
    <div
      className="op-modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !busyRef.current) onCloseRef.current();
      }}
    >
      <div
        className="op-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={subtitle ? subId : undefined}
        ref={panelRef}
        tabIndex={-1}
      >
        <div className="op-modal__head">
          <div className="op-modal__heading">
            <span className="op-modal__icon" aria-hidden="true">
              {icon}
            </span>
            <div>
              <h2 className="op-modal__title" id={titleId}>
                {title}
              </h2>
              {subtitle && (
                <p className="op-modal__sub" id={subId}>
                  {subtitle}
                </p>
              )}
            </div>
          </div>
          <button
            type="button"
            className="op-iconbtn op-modal__close"
            onClick={onClose}
            disabled={busy}
            aria-label="Close dialog"
          >
            <X size={19} aria-hidden="true" />
          </button>
        </div>
        <div className="op-modal__body">{children}</div>
      </div>
    </div>,
    document.body
  );
}
