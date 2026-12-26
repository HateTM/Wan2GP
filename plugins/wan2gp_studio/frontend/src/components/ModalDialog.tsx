import {
  useId,
  useLayoutEffect,
  useRef,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
} from "react";

const FOCUSABLE_SELECTOR = [
  "button:enabled",
  "input:enabled",
  "select:enabled",
  "textarea:enabled",
  "a[href]",
  "summary",
  "audio[controls]",
  "video[controls]",
  "[tabindex]:not([tabindex='-1'])",
].join(", ");

export function dialogFocusable(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)).filter(
    (control) => control.getClientRects().length > 0 && control.getAttribute("aria-hidden") !== "true",
  );
}

export function cycleDialogFocus(event: KeyboardEvent<HTMLElement>) {
  if (event.key !== "Tab") return;
  const controls = dialogFocusable(event.currentTarget);
  const first = controls[0];
  const last = controls.at(-1);
  if (!first || !last) return;
  if (event.shiftKey ? document.activeElement === first : document.activeElement === last) {
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
}

export interface ModalDialogProps {
  className?: string;
  ariaLabel?: string;
  ariaLabelledBy?: string;
  ariaDescribedBy?: string;
  testId?: string;
  onClose: () => void;
  onCancel?: () => void;
  closeOnBackdrop?: boolean;
  initialFocusRef?: RefObject<HTMLElement | null>;
  children: ReactNode;
}

/** Native modal dialog with focus trap, initial focus and return-to-opener behavior. */
export function ModalDialog({
  className = "lightbox-backdrop",
  ariaLabel,
  ariaLabelledBy,
  ariaDescribedBy,
  testId,
  onClose,
  onCancel,
  closeOnBackdrop = true,
  initialFocusRef,
  children,
}: ModalDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    const opener = document.activeElement;
    if (!dialog.open) dialog.showModal();
    const target =
      initialFocusRef?.current
      ?? dialog.querySelector<HTMLElement>("[data-autofocus]")
      ?? dialogFocusable(dialog)[0]
      ?? dialog;
    target.focus();
    return () => {
      if (dialog.open) dialog.close();
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
    // Initial focus is captured once when the modal mounts.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <dialog
      ref={dialogRef}
      className={className}
      aria-modal="true"
      aria-label={ariaLabel}
      aria-labelledby={ariaLabelledBy}
      aria-describedby={ariaDescribedBy}
      data-testid={testId}
      onKeyDown={cycleDialogFocus}
      onCancel={(event) => {
        if (onCancel) onCancel();
        else {
          event.preventDefault();
          onClose();
        }
      }}
      onClick={(event) => {
        if (closeOnBackdrop && event.target === event.currentTarget) onClose();
      }}
    >
      {children}
    </dialog>
  );
}

export interface ConfirmDialogProps {
  title: string;
  description?: ReactNode;
  confirmLabel: string;
  cancelLabel?: string;
  secondaryAction?: { label: string; onClick: () => void };
  danger?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

/** In-app confirmation built on the native dialog so focus and Escape behave consistently. */
export function ConfirmDialog({
  title,
  description,
  confirmLabel,
  cancelLabel = "Cancel",
  secondaryAction,
  danger = false,
  busy = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const titleId = useId();
  const descriptionId = useId();
  const cancelRef = useRef<HTMLButtonElement>(null);
  return (
    <ModalDialog
      className="lightbox-backdrop confirm-backdrop"
      ariaLabelledBy={titleId}
      ariaDescribedBy={description ? descriptionId : undefined}
      onCancel={() => {
        if (!busy) onCancel();
      }}
      onClose={() => {
        if (!busy) onCancel();
      }}
      initialFocusRef={cancelRef}
    >
      <div className="card confirm-dialog">
        <h3 id={titleId}>{title}</h3>
        {description ? <div id={descriptionId} className="confirm-dialog-body">{description}</div> : null}
        <div className="confirm-dialog-actions">
          <button ref={cancelRef} type="button" className="btn btn-quiet" disabled={busy} onClick={onCancel}>
            {cancelLabel}
          </button>
          {secondaryAction ? (
            <button type="button" className="btn" disabled={busy} onClick={secondaryAction.onClick}>
              {secondaryAction.label}
            </button>
          ) : null}
          <button
            type="button"
            className={`btn ${danger ? "btn-danger" : "btn-primary"}`}
            disabled={busy}
            onClick={onConfirm}
          >
            {busy ? "Working…" : confirmLabel}
          </button>
        </div>
      </div>
    </ModalDialog>
  );
}
