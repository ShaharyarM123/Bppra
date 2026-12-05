// Confirmation popup — unsubscribe/delete se pehle "Do you want to proceed?"
// Agar user OK kare to email/record DB se poori tarah remove ho jata hai.
export default function ConfirmPopup({
  open,
  title,
  message,
  confirmLabel = 'Yes, proceed',
  cancelLabel = 'Cancel',
  busy = false,
  onConfirm,
  onCancel,
}) {
  if (!open) return null
  return (
    <div
      className="confirm-backdrop"
      role="presentation"
      onClick={busy ? undefined : onCancel}
    >
      <div
        className="confirm-pop"
        role="alertdialog"
        aria-modal="true"
        aria-label={title}
        onClick={(e) => e.stopPropagation()}
      >
        <span className="confirm-emoji" aria-hidden="true">⚠️</span>
        <b>{title}</b>
        <p>{message}</p>
        <div className="confirm-actions">
          <button
            type="button"
            className="confirm-no"
            onClick={onCancel}
            disabled={busy}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            className="confirm-yes"
            onClick={onConfirm}
            disabled={busy}
          >
            {busy ? '…' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  )
}
