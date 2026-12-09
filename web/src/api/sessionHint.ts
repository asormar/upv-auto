// Synchronous "is there a stored Supabase session?" hint, read from
// localStorage without loading supabase-js.
//
// supabase-js persists its session under `sb-<project-ref>-auth-token`
// (the default `auth.storageKey`; see `api/supabase.ts`, which keeps that
// default so already-stored sessions survive). The mere presence of that
// key decides what `AuthGate` paints first: no stored session -> the
// sign-in form can render immediately, without downloading the Supabase
// vendor chunk; a stored session -> the gate shows its loading step while
// supabase-js loads and resolves the session for real. The hint is never
// authoritative: once the library loads, `getSession()`/
// `onAuthStateChange()` settle expired, revoked or corrupt entries exactly
// as before (an expired session still ends on the sign-in form).

const STORED_SESSION_KEY = /^sb-.+-auth-token(\.\d+)?$/;

/** True when localStorage holds a supabase-js auth entry. Any storage
 * failure (private mode, blocked storage) reads as "none", which only
 * costs a later correction once supabase-js loads and finds the session. */
export function hasStoredSession(): boolean {
  try {
    for (let index = 0; index < localStorage.length; index += 1) {
      const key = localStorage.key(index);
      if (key !== null && STORED_SESSION_KEY.test(key)) return true;
    }
    return false;
  } catch {
    return false;
  }
}
