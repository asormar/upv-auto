import { useId, useState, type FormEvent } from "react";
import { signIn, signUp } from "../api";
import { Eye, EyeOff } from "./icons";

type Mode = "sign-in" | "sign-up";

/** Turns a thrown error into human Spanish. `signIn`/`signUp` (api/supabase.ts)
 * already translate known Supabase auth error shapes; this only catches the
 * raw, browser-worded failures that slip past that layer (a dropped
 * connection, a stalled request) before they reach the screen. */
function describeAuthError(cause: unknown): string {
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

/** Email + password sign-in/sign-up (user-accounts spec). Toggles between
 * the two modes in place rather than as separate routes/screens. */
export function SignIn() {
  const [mode, setMode] = useState<Mode>("sign-in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [reveal, setReveal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const emailId = useId();
  const passwordId = useId();
  const errorId = useId();

  const switchMode = () => {
    setMode((current) => (current === "sign-in" ? "sign-up" : "sign-in"));
    setError(null);
    setInfo(null);
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setInfo(null);
    try {
      if (mode === "sign-up") {
        await signUp(email, password);
        setInfo("Cuenta creada. Ya tienes la sesión iniciada.");
      } else {
        await signIn(email, password);
      }
    } catch (cause) {
      setError(describeAuthError(cause));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div className="puerta__cabecera">
        <h1>{mode === "sign-in" ? "Inicia sesión" : "Crea tu cuenta"}</h1>
        {/* T47: say what the product does before asking for anything. */}
        <p>
          upv-auto reserva por ti las horas de musculación del polideportivo de Vera cada sábado a las
          10:01. Tú solo dejas tu cola de horas durante la semana.
        </p>
        <p className="nota">
          {mode === "sign-in"
            ? "Usa el correo con el que te registraste."
            : "Solo hacen falta un correo y una contraseña. No hay correo de confirmación: podrás continuar enseguida."}
        </p>
      </div>
      {error && (
        <p className="aviso aviso--error" role="alert" id={errorId}>
          {error}
        </p>
      )}
      {info && (
        <p className="aviso aviso--exito" role="status">
          {info}
        </p>
      )}
      <form onSubmit={submit}>
        <div className="campo">
          <label className="campo__etiqueta" htmlFor={emailId}>
            Correo
          </label>
          <input
            className="campo__control"
            id={emailId}
            type="email"
            autoComplete="email"
            required
            value={email}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? errorId : undefined}
            onChange={(event) => setEmail(event.target.value)}
          />
        </div>
        <div className="campo">
          <label className="campo__etiqueta" htmlFor={passwordId}>
            Contraseña
          </label>
          <div className="ojo">
            <input
              className="campo__control"
              id={passwordId}
              type={reveal ? "text" : "password"}
              autoComplete={mode === "sign-in" ? "current-password" : "new-password"}
              minLength={6}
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
        <button className="boton" type="submit" disabled={busy} aria-busy={busy}>
          {busy
            ? mode === "sign-up"
              ? "Creando cuenta…"
              : "Entrando…"
            : mode === "sign-in"
              ? "Entrar"
              : "Crear cuenta"}
        </button>
      </form>
      <button className="enlace" type="button" onClick={switchMode}>
        {mode === "sign-in" ? "¿No tienes cuenta? Regístrate" : "¿Ya tienes cuenta? Inicia sesión"}
      </button>
    </>
  );
}
