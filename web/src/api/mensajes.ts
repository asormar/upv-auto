// User-facing Spanish copy for API failures (decision D6: one sentence per
// idea, everything in Spanish, and no raw Supabase/browser message in English
// ever reaches the screen). Centralized here so each repeated message is
// defined exactly once and reused. The original error always goes to
// `console.error` for debugging via `failWith`/inline logging, never to the
// UI. Comments stay in English per codebase convention; strings are Spanish.

/** Signed-out/expired session (refresh `unauthorized`, friends
 * `not_signed_in`, and a missing local session all mean the same thing). */
export const SESSION_EXPIRED_MESSAGE = "Tu sesión ha caducado. Vuelve a iniciar sesión.";

/** Unknown auth/friend operation failure (previously the template
 * «No se pudo completar la operación: ${original message}»). */
export const OPERATION_FAILED_MESSAGE = "No se pudo completar la operación. Inténtalo de nuevo.";

export const CONFIG_LOAD_FAILED_MESSAGE = "No se pudo cargar la configuración. Recarga la página.";
export const SCHEDULE_LOAD_FAILED_MESSAGE = "No se pudo cargar tu horario. Inténtalo de nuevo en un momento.";
export const PROFILE_LOAD_FAILED_MESSAGE = "No se pudo cargar tu perfil. Inténtalo de nuevo.";
export const CREDENTIALS_LOAD_FAILED_MESSAGE =
  "No se pudieron leer tus credenciales guardadas. Inténtalo de nuevo.";
export const CREDENTIALS_SAVE_FAILED_MESSAGE = "No se pudieron guardar tus credenciales. Inténtalo de nuevo.";
export const ACCOUNT_DELETE_FAILED_MESSAGE = "No se pudo eliminar tu cuenta. Inténtalo de nuevo.";

export const QUEUE_SAVE_FAILED_MESSAGE = "No se han podido guardar tus horas. Vuelve a intentarlo.";

export const GROUP_NAME_MESSAGE = "Ponle un nombre al grupo.";
/** Any group change that failed for a reason with no wording of its own. */
export const GROUP_SAVE_FAILED_MESSAGE = "No se ha podido guardar el cambio del grupo. Vuelve a intentarlo.";

export const AVATAR_SAVE_FAILED_MESSAGE = "No se pudo guardar la foto. Prueba con otra imagen.";
export const AVATAR_REMOVE_FAILED_MESSAGE = "No se pudo quitar la foto. Inténtalo de nuevo.";
export const ALIAS_SAVE_FAILED_MESSAGE = "No se pudo guardar tu alias. Inténtalo de nuevo.";

export const IMAGE_UNREADABLE_MESSAGE = "No se pudo leer esa imagen.";

/** Manual-refresh rate limit (text 19). The server enforces 1 manual
 * refresh per 5 minutes (`claim_refresh`, supabase/migrations:
 * `interval '5 minutes'`; `supabase/functions/refresh` returns
 * `rate_limited`). This is an informative notice, not a failure — see
 * `messageKind` in `useRefreshStatus`. */
export const REFRESH_RATE_LIMITED_MESSAGE =
  "Ya has actualizado hace poco. Podrás volver a hacerlo en 5 minutos.";
export const REFRESH_DISPATCH_FAILED_MESSAGE =
  "No se pudo iniciar la actualización. Inténtalo de nuevo en unos minutos.";
export const REFRESH_UNAVAILABLE_MESSAGE = "La actualización no está disponible ahora mismo.";
/** `claim_failed` (refresh Edge Function HTTP 500): the server could not
 * claim/process the refresh request. Distinct from `invalid_trigger`. */
export const REFRESH_CLAIM_FAILED_MESSAGE =
  "No se pudo procesar la actualización. Inténtalo de nuevo en unos minutos.";
/** `invalid_trigger` (HTTP 400): the request itself was not understood. */
export const REFRESH_INVALID_TRIGGER_MESSAGE =
  "La solicitud de actualización no era válida. Recarga la página e inténtalo de nuevo.";
/** Unknown refresh failure (any unrecognized code or transport error). */
export const REFRESH_FAILED_MESSAGE =
  "No se pudo actualizar el horario. Inténtalo de nuevo en unos minutos.";
/** `credentials_rejected`: the stored UPV password was already rejected by
 * the CAS, so no refresh is claimed until the user saves new credentials
 * (the refresh Edge Function's 409, and a finished request's `error_code`). */
export const REFRESH_CREDENTIALS_REJECTED_MESSAGE =
  "La UPV ha rechazado tu usuario o contraseña. Cámbialos con el botón de la llave.";

/** Local FastAPI backend (`api/local.ts`) failure: the server's `detail` and
 * HTTP status are logged, never shown. */
export const LOCAL_SERVER_FAILED_MESSAGE = "No se pudo hablar con el servidor local. Inténtalo de nuevo.";

/** Logs the original error for debugging and throws the Spanish message the
 * user is allowed to see. */
export function failWith(message: string, cause: unknown): never {
  console.error(cause);
  throw new Error(message);
}
