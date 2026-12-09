// Realtime-driven refresh state (schedule-refresh spec). Subscribes to the
// signed-in user's own `refresh_requests` rows so the existing `refreshing`
// loading UI (`App.tsx`) can stay accurate for the ~1-2 min `refresh.yml`
// takes, without polling. Also fires the sign-in throttled refresh once per
// session and exposes the manual, rate-limited trigger the "Actualizar
// tabla" button already calls. The loading state's visual design is out of
// scope for this change (a later pass); this hook only owns whether a
// refresh is pending and why the last one failed or was rejected.

import { useCallback, useEffect, useRef, useState } from "react";
import {
  BACKEND,
  getLatestRefreshRequest,
  onAuthStateChange,
  requestRefresh,
  subscribeToRefreshRequests,
  type RefreshRequestRow,
} from "../api";
import {
  REFRESH_DISPATCH_FAILED_MESSAGE,
  REFRESH_FAILED_MESSAGE,
  REFRESH_RATE_LIMITED_MESSAGE,
} from "./mensajes";

/** Whether `message` is an informative notice (`info`: the manual-refresh
 * rate limit — the schedule is fine, just not re-read yet) or a failure
 * (`error`). `App.tsx` can style/icon them differently; `null` when there
 * is no message. */
export type RefreshMessageKind = "info" | "error";

export interface RefreshStatus {
  /** True while a refresh is pending for the current user; drives the
   * existing `refreshing` loading UI in `App.tsx`. */
  pending: boolean;
  /** Spanish message for the last rate-limit/throttle rejection or failure, if any. */
  message: string | null;
  /** Kind of `message`: "info" for the manual-refresh rate-limit notice,
   * "error" for a failed refresh, null when `message` is null. Kept beside
   * `message` (which stays a plain string) so existing `App.tsx` keeps
   * compiling unchanged; App should use this to render the rate-limit
   * notice without the alert styling/icon reserved for errors. */
  messageKind: RefreshMessageKind | null;
  /** The manual "Actualizar tabla" button: rate-limited server-side (schedule-refresh
   * spec's "Manual Refresh Rate Limiting"). */
  triggerManualRefresh: () => Promise<void>;
  /** Re-check right after saving new UPV credentials. Uses the "credentials"
   * trigger, which skips the manual 5-minute limit: otherwise a user whose
   * login was just rejected cannot verify the credentials they just fixed,
   * and the app keeps showing the old failure. */
  triggerCredentialsRefresh: () => Promise<void>;
}

/** Spanish copy for a `refresh_requests.error_code` a finished request may
 * carry (`app.refresh_user`'s `finish_request` codes and `claim_refresh`'s
 * own `expired`). Unrecognized codes fall back to a generic message. */
const DONE_ERRORS: Record<string, string> = {
  credentials_rejected:
    "La UPV ha rechazado tu usuario o contraseña. Cámbialos con el botón de la llave.",
  credentials_unavailable: "No se pudieron leer tus credenciales guardadas. Vuelve a introducirlas.",
  fetch_failed: "No se pudo obtener tu horario de la UPV. Se volverá a intentar más tarde.",
  error: "Ha ocurrido un error inesperado al actualizar tu horario.",
  expired: "La solicitud de actualización caducó. Pulsa Actualizar de nuevo.",
  dispatch_failed: REFRESH_DISPATCH_FAILED_MESSAGE,
};

/**
 * @param onRefreshed called every time a pending refresh finishes
 * successfully, so the caller can reload the cached schedule.
 */
export function useRefreshStatus(onRefreshed: () => void): RefreshStatus {
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [messageKind, setMessageKind] = useState<RefreshMessageKind | null>(null);
  const onRefreshedRef = useRef(onRefreshed);
  onRefreshedRef.current = onRefreshed;
  const signInFiredRef = useRef(false);

  const handleRow = useCallback((row: RefreshRequestRow) => {
    if (row.status === "pending") {
      setPending(true);
      return;
    }
    setPending(false);
    if (row.status === "failed") {
      // A finished refresh that failed is always an error, never info.
      setMessage(DONE_ERRORS[row.error_code ?? ""] ?? REFRESH_FAILED_MESSAGE);
      setMessageKind("error");
      return;
    }
    setMessage(null);
    setMessageKind(null);
    onRefreshedRef.current();
  }, []);

  useEffect(() => {
    if (BACKEND === "local") return;
    let cancelled = false;
    let unsubscribeChannel: (() => void) | null = null;
    let subscribedUserId: string | null = null;

    // `onAuthStateChange` fires immediately with the current session (or
    // `null`), so this both seeds the initial state and reacts to sign-out.
    const unsubscribeAuth = onAuthStateChange((session) => {
      // Token refreshes and tab refocuses emit a new session for the same
      // user: resubscribing and re-seeding then would only churn the channel.
      const userId = session?.user.id ?? null;
      if (userId === subscribedUserId) return;
      subscribedUserId = userId;

      unsubscribeChannel?.();
      unsubscribeChannel = null;

      if (!session) {
        signInFiredRef.current = false;
        setPending(false);
        setMessage(null);
        setMessageKind(null);
        return;
      }

      unsubscribeChannel = subscribeToRefreshRequests(session.user.id, handleRow);

      // A refresh may already have been pending before this page loaded
      // (e.g. the manual button was clicked, then the tab was closed) —
      // the Realtime subscription above only sees *changes* from now on,
      // so seed the current state with one read.
      void getLatestRefreshRequest()
        .then((row) => {
          if (!cancelled && row) handleRow(row);
        })
        .catch(() => {
          // Best-effort seed only; the subscription above still catches
          // the next change regardless.
        });

      // Sign-in triggered refresh (schedule-refresh spec's "Sign-In
      // Triggered Refresh"), fired once per signed-in session.
      // `claim_refresh` throttles this server-side (6h since the last
      // successful refresh), so a throttled response is silent, not an
      // error — the cached schedule is served as-is either way.
      if (!signInFiredRef.current) {
        signInFiredRef.current = true;
        // Optimistic: the loading state starts with the click-equivalent
        // (signing in), not when the Edge Function answers a second later.
        setPending(true);
        void requestRefresh("signin")
          .then(({ dispatched }) => {
            // Throttled sign-in: no run will ever report back, so stop
            // showing a load that is not happening.
            if (!dispatched) setPending(false);
          })
          .catch(() => {
            // Offline or the Edge Function is unreachable: keep the cached
            // schedule (schedule-refresh spec's "Cached Schedule Served").
            setPending(false);
          });
      }
    });

    return () => {
      cancelled = true;
      unsubscribeChannel?.();
      unsubscribeAuth();
    };
  }, [handleRow]);

  const trigger = useCallback(async (kind: "manual" | "credentials") => {
    setMessage(null);
    setMessageKind(null);
    // Feedback belongs to the click, not to the round trip: invoking the
    // Edge Function (which calls GitHub) takes a noticeable moment, and a
    // button that does nothing meanwhile reads as broken.
    setPending(true);
    try {
      await requestRefresh(kind);
    } catch (cause) {
      setPending(false);
      // `requestRefresh` only throws already-translated Spanish Errors
      // (api/supabase.ts + mensajes.ts); anything else is unexpected, so
      // log it and show the generic refresh sentence instead of String(it).
      let text = REFRESH_FAILED_MESSAGE;
      if (cause instanceof Error) {
        text = cause.message;
      } else {
        console.error(cause);
      }
      setMessage(text);
      // The rate-limit rejection is informative (schedule still valid),
      // every other rejection is an error. Compared against the shared
      // constant api/supabase.ts throws, so the two cannot drift apart.
      setMessageKind(text === REFRESH_RATE_LIMITED_MESSAGE ? "info" : "error");
    }
  }, []);

  const triggerManualRefresh = useCallback(() => trigger("manual"), [trigger]);
  const triggerCredentialsRefresh = useCallback(() => trigger("credentials"), [trigger]);

  return { pending, message, messageKind, triggerManualRefresh, triggerCredentialsRefresh };
}
