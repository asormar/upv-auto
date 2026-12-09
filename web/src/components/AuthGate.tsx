import { Suspense, lazy, useEffect, useState, type ReactNode } from "react";
import type { Session } from "@supabase/supabase-js";
import { BACKEND, getSession, hasCredentials, onAuthStateChange } from "../api";
import { hasStoredSession } from "../api/sessionHint";
import { Clock, Refresh } from "./icons";
import { SignIn } from "./SignIn";
import { ThemeToggle } from "./ThemeToggle";

// Only needed after a successful sign-in with no saved UPV credentials;
// the signed-out screen never downloads it (nor the sealing path it ends
// in). The fallback reuses the gate's own loading hint, so the card keeps
// the size the "Cargando…" step already gave it.
const CredentialsForm = lazy(() =>
  import("./CredentialsForm").then((module) => ({ default: module.CredentialsForm })),
);

type GateState =
  | { phase: "loading" }
  | { phase: "signed-out" }
  | { phase: "needs-credentials" }
  | { phase: "ready" };

/**
 * Gates the app behind Supabase auth + a saved UPV credential (user-accounts
 * and credential-custody specs). Under `VITE_BACKEND=local` there is no
 * account system at all — `serve --demo`/local dev render the app directly.
 */
export function AuthGate({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  // First paint decides from the localStorage hint alone (see
  // `api/sessionHint.ts`): with no stored session the sign-in form renders
  // right away, while supabase-js loads in parallel behind the first
  // effect; with one stored, the gate looks exactly as it always has
  // ("Cargando…", then the session checks). The hint only picks the first
  // paint — `getSession()` below stays authoritative, so an expired or
  // revoked stored session still lands on the sign-in form.
  const [state, setState] = useState<GateState>(() =>
    BACKEND === "local" || hasStoredSession() ? { phase: "loading" } : { phase: "signed-out" },
  );
  // supabase-js hands out a new Session object on every token refresh and tab
  // refocus; only a change of *user* should send the gate back to checking.
  // `undefined` still means "not known yet".
  const userId = session === undefined ? undefined : (session?.user.id ?? null);

  useEffect(() => {
    if (BACKEND === "local") return;
    let cancelled = false;
    // Loading supabase-js starts here, in parallel with the first paint:
    // with no stored session the hint already painted the sign-in form, so
    // nothing waits on this; with one, the gate's loading step covers it,
    // as before. (Deferring this start to `load`+idle was measured and
    // dropped: mobile LCP did not move, because the chunk was not what the
    // first paint was waiting on.)
    void getSession()
      .then((current) => {
        if (!cancelled) setSession(current);
      })
      .catch(() => {
        // The chunk (or its env config) failed to load: fall back to the
        // sign-in form instead of stranding the gate on "Cargando…". When
        // there was no stored session the form is already up; when there
        // was one, signing in again is the working retry.
        if (!cancelled) setSession(null);
      });
    const unsubscribe = onAuthStateChange((next) => setSession(next));
    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, []);

  useEffect(() => {
    if (BACKEND === "local" || userId === undefined) return;
    if (userId === null) {
      setState({ phase: "signed-out" });
      return;
    }
    let cancelled = false;
    setState({ phase: "loading" });
    void hasCredentials()
      .then((present) => {
        if (!cancelled) setState({ phase: present ? "ready" : "needs-credentials" });
      })
      .catch(() => {
        // RLS gives an authenticated user nothing to fail on for their own
        // row; treat any read failure as "not saved yet" rather than
        // stalling the gate on a transient error. This only runs when the
        // user changes, so a signed-in user is never demoted by a later blip.
        if (!cancelled) setState({ phase: "needs-credentials" });
      });
    return () => {
      cancelled = true;
    };
  }, [userId]);

  if (BACKEND === "local" || state.phase === "ready") return <>{children}</>;

  return (
    <div className="authgate">
      <div className="authgate-card card">
        <span className="brand authgate-brand">
          <span className="mark">
            <Clock />
          </span>
          upv-auto
        </span>
        {/* Keyed by phase so each step (loading → sign-in → credentials) gets
            its own short settle instead of jumping straight to the next. */}
        <div className="authgate-step" key={state.phase}>
          {state.phase === "loading" && (
            <p className="authgate-hint authgate-loading">
              <span className="spin">
                <Refresh size={14} />
              </span>
              Cargando…
            </p>
          )}
          {state.phase === "signed-out" && <SignIn />}
          {state.phase === "needs-credentials" && (
            <Suspense
              fallback={
                <p className="authgate-hint authgate-loading">
                  <span className="spin">
                    <Refresh size={14} />
                  </span>
                  Cargando…
                </p>
              }
            >
              <CredentialsForm onSaved={() => setState({ phase: "ready" })} />
            </Suspense>
          )}
        </div>
      </div>
      <div className="authgate-theme">
        <ThemeToggle />
      </div>
    </div>
  );
}
