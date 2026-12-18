import type { ReactNode } from "react";
import { Button } from "../../components/ui";
import OpModal from "./OpModal";

/** Small confirmation dialog used for driver actions (rotate code, deactivate, activate). */
export default function ConfirmDialog({
  open,
  title,
  body,
  confirmLabel,
  tone = "primary",
  icon,
  busy = false,
  onCancel,
  onConfirm,
}: {
  open: boolean;
  title: string;
  body: ReactNode;
  confirmLabel: string;
  tone?: "primary" | "danger";
  icon?: ReactNode;
  busy?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <OpModal open={open} title={title} icon={icon} busy={busy} onClose={onCancel}>
      <div className="op-confirm">
        <p className="op-confirm__text">{body}</p>
      </div>
      <div className="op-modal__actions">
        <Button variant="secondary" onClick={onCancel} disabled={busy}>
          Cancel
        </Button>
        <Button
          variant={tone === "danger" ? "danger" : "primary"}
          loading={busy}
          onClick={onConfirm}
        >
          {confirmLabel}
        </Button>
      </div>
    </OpModal>
  );
}
