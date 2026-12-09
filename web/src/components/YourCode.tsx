import { useId, useState } from "react";
import { COPIED_CODE_MESSAGE, COPIED_SHARE_MESSAGE, groupCode } from "../friendsMessages";

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/**
 * The user's own code, ready to hand over: copy the bare code, or copy a
 * message that also carries the link to the web, to paste into any chat.
 * What was copied is announced at the top of the panel (maqueta, texto 15).
 */
export function YourCode({
  code,
  loading,
  onNote,
}: {
  code: string | null;
  loading: boolean;
  onNote: (text: string, kind?: "exito" | "error") => void;
}) {
  const titleId = useId();
  const [busy, setBusy] = useState(false);

  const copy = async () => {
    if (!code || busy) return;
    setBusy(true);
    const ok = await copyText(code);
    onNote(ok ? COPIED_CODE_MESSAGE : "No se pudo copiar", ok ? undefined : "error");
    setBusy(false);
  };

  const share = async () => {
    if (!code || busy) return;
    setBusy(true);
    // The grouped code is easier to read in a chat, and the add field strips
    // the space when it is pasted back.
    const message = `¿Quieres ser mi amigo? Este es mi código: ${groupCode(code)}\n${location.origin}${location.pathname}`;
    const ok = await copyText(message);
    onNote(ok ? COPIED_SHARE_MESSAGE : "No se pudo copiar", ok ? undefined : "error");
    setBusy(false);
  };

  return (
    <section className="seccion" aria-labelledby={titleId} aria-busy={loading}>
      <h3 id={titleId}>Tu código</h3>
      <div className="fila amigos-codigo-fila">
        {code ? (
          <span className="codigo">{groupCode(code)}</span>
        ) : loading ? (
          <span className="amigos-codigo-esqueleto" aria-hidden="true" />
        ) : (
          <span className="nota">No disponible por ahora</span>
        )}
        <button
          className="boton boton--secundario boton--peq"
          type="button"
          disabled={!code || busy}
          onClick={() => void copy()}
        >
          Copiar
        </button>
        <button
          className="boton boton--secundario boton--peq"
          type="button"
          disabled={!code || busy}
          onClick={() => void share()}
        >
          Compartir
        </button>
      </div>
    </section>
  );
}
