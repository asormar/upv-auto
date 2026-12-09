import { useId, useRef, useState, type FormEvent } from "react";
import type { SendOutcome } from "../api/useFriends";
import {
  CODE_LENGTH,
  INCOMPLETE_CODE_MESSAGE,
  OWN_CODE_MESSAGE,
  guidanceFor,
  messageOf,
  sentText,
} from "../friendsMessages";
import { Refresh } from "./icons";

/**
 * Typing a friend's code and sending the request. Errors sit under the field
 * (DS-CAMPO-01): submitting short names the problem instead of a disabled
 * button that explains nothing, and your own full code is refused as soon as
 * it is complete rather than after a round trip.
 */
export function AddFriend({
  ownCode,
  onSend,
  onNote,
}: {
  ownCode: string | null;
  onSend: (code: string) => Promise<SendOutcome>;
  /** Shows a transient success/error notice at the top of the panel (maqueta). */
  onNote: (text: string, kind?: "exito" | "error") => void;
}) {
  const inputId = useId();
  const errorId = useId();
  const input = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const complete = code.length === CODE_LENGTH;
  const isOwn = complete && ownCode !== null && code === ownCode.toUpperCase();
  const shown = isOwn ? OWN_CODE_MESSAGE : error;
  const guidance = shown && !isOwn ? guidanceFor(shown) : null;

  const send = async (event: FormEvent) => {
    event.preventDefault();
    if (sending) return;
    if (!complete) {
      setError(INCOMPLETE_CODE_MESSAGE);
      return;
    }
    if (isOwn) return;
    setSending(true);
    setError(null);
    try {
      onNote(sentText(await onSend(code)));
      setCode("");
      // The sent note takes the place of a disabled field: keep the focus on
      // the field instead of letting it fall to the page. Not on a phone,
      // where that would pop the keyboard up over the confirmation.
      if (window.matchMedia("(pointer: fine)").matches) input.current?.focus();
    } catch (cause) {
      setError(messageOf(cause));
    } finally {
      setSending(false);
    }
  };

  return (
    <form className="campo" onSubmit={send} noValidate>
      <label className="campo__etiqueta" htmlFor={inputId}>
        Código de tu amigo
      </label>
      <div className="fila amigos-campo-fila">
        {/* Phone keyboards capitalise, autocorrect and suggest by default,
            which silently mangles a code that has to match exactly. */}
        <input
          ref={input}
          id={inputId}
          className="campo__control amigos-codigoin"
          type="text"
          inputMode="text"
          autoCapitalize="characters"
          autoCorrect="off"
          autoComplete="off"
          spellCheck={false}
          value={code}
          aria-invalid={shown ? true : undefined}
          aria-describedby={shown ? errorId : undefined}
          onChange={(event) => {
            // Sliced here, not with `maxLength`, so a pasted "ABCD EFGH"
            // loses its space before it is cut to length.
            setCode(event.target.value.toUpperCase().replace(/\s+/g, "").slice(0, CODE_LENGTH));
            setError(null);
          }}
        />
        <button
          className="boton"
          type="submit"
          // Stays enabled while sending (the handler ignores a second press)
          // and while short (so the incomplete-code error can be shown):
          // the focus it holds is not dropped mid-request either way.
          disabled={isOwn}
          aria-busy={sending}
        >
          {sending && (
            <span className="girando" aria-hidden="true">
              <Refresh size={14} />
            </span>
          )}
          Enviar solicitud
        </button>
      </div>
      {shown && (
        <p className="campo__error" role="alert" id={errorId}>
          {shown}
          {guidance && <span className="amigos-ayuda">{guidance}</span>}
        </p>
      )}
    </form>
  );
}
