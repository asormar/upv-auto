import { useEffect, useRef, useState, type ReactNode } from "react";
import type { Friend } from "../api";
import { Avatar } from "./Avatar";

const CONFIRM_MS = 4000;

/**
 * One person with the actions that fit their relation to the user.
 *
 * `entering` is read once, when the row mounts: a row that was already there
 * when the list opened never animates, and one that shows up afterwards
 * (a remote request, the user's own action) rises into place.
 */
export function FriendRow({
  friend,
  entering,
  highlighted,
  children,
}: {
  friend: Friend;
  entering: boolean;
  highlighted: boolean;
  /** The actions for this relation, rendered after the person. */
  children: ReactNode;
}) {
  const [enter] = useState(entering);
  return (
    <li
      className={`fila fila--persona${enter ? " persona--entrando" : ""}${highlighted ? " persona--resaltada" : ""}`}
    >
      <span className="persona">
        <Avatar name={friend.alias} src={friend.avatar} size={32} />
        <span className="persona__alias" title={friend.alias}>
          {friend.alias}
        </span>
      </span>
      {children}
    </li>
  );
}

/** Accept (the likely answer) and decline an incoming request. */
export function RequestActions({
  alias,
  disabled,
  onAccept,
  onDecline,
}: {
  alias: string;
  disabled: boolean;
  onAccept: () => void;
  onDecline: () => void;
}) {
  return (
    <>
      <button
        className="boton boton--peq"
        type="button"
        disabled={disabled}
        onClick={onAccept}
        aria-label={`Aceptar a ${alias}`}
      >
        Aceptar
      </button>
      <button
        className="boton boton--secundario boton--peq"
        type="button"
        disabled={disabled}
        onClick={onDecline}
        aria-label={`Rechazar a ${alias}`}
      >
        Rechazar
      </button>
    </>
  );
}

/** Withdraws a request the user sent. */
export function WithdrawButton({
  alias,
  disabled,
  onWithdraw,
}: {
  alias: string;
  disabled: boolean;
  onWithdraw: () => void;
}) {
  return (
    <button
      className="boton boton--secundario boton--peq"
      type="button"
      disabled={disabled}
      onClick={onWithdraw}
      aria-label={`Retirar la solicitud a ${alias}`}
    >
      Retirar
    </button>
  );
}

/** Removing a friend cannot be undone, so the first press only asks. */
export function RemoveButton({
  alias,
  disabled,
  onConfirm,
}: {
  alias: string;
  disabled: boolean;
  onConfirm: () => void;
}) {
  const [asking, setAsking] = useState(false);
  const confirmButton = useRef<HTMLButtonElement>(null);

  // Walking away from the question cancels it. Touch browsers may not blur a
  // tapped button, hence the timer as well.
  useEffect(() => {
    if (!asking) return;
    // The question is now the row's action: put the focus on its answer.
    confirmButton.current?.focus();
    const timer = window.setTimeout(() => setAsking(false), CONFIRM_MS);
    return () => window.clearTimeout(timer);
  }, [asking]);

  if (!asking) {
    return (
      <button
        className="boton boton--secundario boton--peq"
        type="button"
        disabled={disabled}
        onClick={() => setAsking(true)}
        aria-label={`Eliminar a ${alias}`}
      >
        Eliminar
      </button>
    );
  }

  return (
    <>
      <button
        ref={confirmButton}
        className="boton boton--peligro boton--peq"
        type="button"
        disabled={disabled}
        onBlur={() => setAsking(false)}
        onClick={onConfirm}
        aria-label={`Confirmar: eliminar a ${alias}`}
      >
        Sí, eliminar
      </button>
      <button
        className="boton boton--secundario boton--peq"
        type="button"
        disabled={disabled}
        onClick={() => setAsking(false)}
      >
        No
      </button>
      <span className="oculto-lector" role="status">
        {`¿Seguro? Pulsa de nuevo para eliminar a ${alias}.`}
      </span>
    </>
  );
}
