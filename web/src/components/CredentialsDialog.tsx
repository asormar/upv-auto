import { useEffect, useId, useRef } from "react";
import { CredentialsForm } from "./CredentialsForm";
import { Close } from "./icons";

/**
 * The form to replace stored UPV credentials, as a native modal `<dialog>`:
 * `showModal()` brings its own focus trap and Escape handling, and closing
 * returns focus to the trigger. The dialog heading sits in `dialogo__cabeza`;
 * the form below only carries the help note and the fields.
 */
export function CredentialsDialog({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const titleId = useId();
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) {
      dialog.showModal();
      dialog.querySelector("input")?.focus();
    }
    // Close before unmounting: `close()` hands focus back to the button that
    // opened it (removing an open dialog would drop focus on the body).
    return () => {
      if (dialog?.open) dialog.close();
    };
  }, []);

  return (
    <dialog
      className="dialogo"
      aria-labelledby={titleId}
      ref={dialogRef}
      onCancel={(event) => {
        // Escape: close through the parent so its state (which unmounts this
        // dialog) stays the single source of truth.
        event.preventDefault();
        onClose();
      }}
    >
      <div className="dialogo__cabeza">
        <h2 id={titleId}>Cambiar tus credenciales</h2>
        <button className="cerrar" type="button" onClick={onClose} aria-label="Cerrar">
          <Close size={20} />
        </button>
      </div>
      <div className="dialogo__cuerpo">
        <CredentialsForm
          title="Cambiar tus credenciales"
          submitLabel="Guardar y actualizar"
          headingLevel="h2"
          headingId={titleId}
          onCancel={onClose}
          onSaved={onSaved}
        />
      </div>
    </dialog>
  );
}
