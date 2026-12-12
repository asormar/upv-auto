import { useId, useState, type FormEvent } from "react";
import { saveCredentials } from "../api";
import { Eye, EyeOff } from "./icons";

/** Turns a thrown error into human Spanish. `saveCredentials` (api/supabase.ts)
 * already translates known Postgres/auth error shapes; this only catches the
 * raw, browser-worded failures that slip past that layer (a dropped
 * connection, a stalled request) before they reach the screen. */
function describeSaveError(cause: unknown): string {
  const message = cause instanceof Error ? cause.message : String(cause);
  const lower = message.toLowerCase();
  if (
    lower.includes("networkerror") ||
    lower.includes("failed to fetch") ||
    lower.includes("load failed") ||
    lower.includes("network request failed")
  ) {
    return "No hay conexión con el servidor. Revisa tu internet e inténtalo de nuevo.";
  }
  if (lower.includes("timeout") || lower.includes("timed out")) {
    return "La operación ha tardado demasiado. Inténtalo de nuevo.";
  }
  return message;
}

/** Collects UPV credentials once per account and seals them in the browser
 * before they ever leave it (credential-custody spec's "Browser-Side
 * Sealing"). Shown by `AuthGate` right after sign-in/sign-up, before the
 * queue is usable; reopened from `CredentialsDialog`, where the dialog owns
 * the heading and this form only adds the help note and the fields. */
export function CredentialsForm({
  onSaved,
  onCancel,
  title = "Tus credenciales de la UPV",
  submitLabel = "Guardar credenciales",
  headingLevel: Heading = "h1",
  headingId,
}: {
  onSaved: () => void;
  /** Only passed when the form is reopened to replace credentials that are
   * already stored, where leaving without changing them is a valid choice. */
  onCancel?: () => void;
  title?: string;
  submitLabel?: string;
  /** "h2" when the form sits inside a dialog that already sits under the page's h1. */
  headingLevel?: "h1" | "h2";
  /** For the dialog's `aria-labelledby` when the heading is rendered here. */
  headingId?: string;
}) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [reveal, setReveal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const usernameId = useId();
  const passwordId = useId();

  const inDialog = onCancel !== undefined;
  const help = inDialog
    ? "Se cifran en tu navegador antes de enviarse. Al guardarlas volvemos a leer tu tabla de la UPV, y así comprobamos que funcionan."
    : "Las usamos solo para leer tu tabla de la UPV y reservar por ti el sábado. Se cifran en tu navegador antes de enviarse y solo nuestros procesos automáticos pueden abrirlas. En un par de minutos comprobamos que funcionan; si la UPV las rechaza, te avisamos y no las volvemos a enviar hasta que las cambies.";

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      // A pasted or autocompleted user often carries stray whitespace; CAS
      // rejects it with the same "invalid credentials" as a wrong password,
      // which is impossible for the user to tell apart. The password is left
      // exactly as typed: spaces can be part of it.
      await saveCredentials(username.trim(), password);
      onSaved();
    } catch (cause) {
      setError(describeSaveError(cause));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {!inDialog && (
        <div className="puerta__cabecera">
          <Heading id={headingId}>{title}</Heading>
          <p>{help}</p>
        </div>
      )}
      {inDialog && <p>{help}</p>}
      <form className="credenciales-form" onSubmit={submit}>
        <div className="campo">
          <label className="campo__etiqueta" htmlFor={usernameId}>
            Usuario UPV
          </label>
          {/* Phone keyboards capitalise the first letter and autocorrect the
              rest by default, which silently turns a valid UPV user into one
              CAS rejects. No `username` / `current-password` autocomplete
              tokens here (or below): they are what the Supabase sign-in uses,
              so a password manager would fill or overwrite that login with the
              UPV one. `off` is often ignored on password fields; `new-password`
              is respected. */}
          <input
            className="campo__control"
            id={usernameId}
            type="text"
            autoComplete="off"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            required
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
        </div>
        <div className="campo">
          <label className="campo__etiqueta" htmlFor={passwordId}>
            Contraseña UPV
          </label>
          <div className="ojo">
            <input
              className="campo__control"
              id={passwordId}
              type={reveal ? "text" : "password"}
              autoComplete="new-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <button
              type="button"
              className="ojo__boton"
              onClick={() => setReveal((current) => !current)}
              aria-pressed={reveal}
              aria-label={reveal ? "Ocultar contraseña" : "Mostrar contraseña"}
            >
              {reveal ? <EyeOff size={20} /> : <Eye size={20} />}
            </button>
          </div>
        </div>
        {error && (
          <p className="aviso aviso--error" role="alert">
            {error}
          </p>
        )}
        <div className="fila">
          {onCancel && (
            <button className="boton boton--secundario" type="button" onClick={onCancel} disabled={busy}>
              Cancelar
            </button>
          )}
          <button className="boton" type="submit" disabled={busy} aria-busy={busy}>
            {busy ? "Cifrando…" : submitLabel}
          </button>
        </div>
      </form>
    </>
  );
}
