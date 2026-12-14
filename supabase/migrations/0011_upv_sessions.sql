-- Reuse the UPV session a refresh login leaves behind, instead of logging
-- in with the password every time.
--
-- A password CAS login costs a few seconds and one more password against
-- `cas.upv.es` per refresh (a lockout risk if something keeps failing),
-- while a session measured alive at least 25h40m idle. So the refresh
-- runner now seals the session its login ends with (same sealed-box key
-- pair as the credentials, see `adapters/sealed_box.py`) and, on the next
-- refresh for that user, tries it first. The password login stays as the
-- fallback for every case where the stored session does not verify.
--
-- 1. `upv_sessions` is its own table, deliberately not a column on
--    `upv_credentials`: that row is writable by its signed-in owner, and a
--    stored session must never be readable (or writable) from the browser
--    at all. RLS is enabled with no policies, and only `service_role` gets
--    table access — `select`/`delete` for its direct PostgREST calls (load
--    and delete); it writes rows only through `save_upv_session()` below.
--    Deleting the auth user removes the row by cascade, like every other
--    per-user table since 0001. As in 0007, revoking from `public` alone
--    would leave the direct grants Supabase's default privileges hand to
--    `anon`/`authenticated`, so all three are revoked explicitly (and
--    `service_role`'s default grant is replaced by the narrow one below).
--
-- 2. `save_upv_session(p_user_id, p_credentials_sealed, p_sealed_session,
--    p_key_id)` (service role only) upserts the sealed session only while
--    `upv_credentials` still holds exactly `p_credentials_sealed` and is
--    not marked rejected (0010), locking that row first (`select ... for
--    update`) so a password change racing the save cannot leave a session
--    sealed for the old password behind. It returns whether it saved.
--
-- 3. A trigger on `upv_credentials` deletes the stored session whenever
--    `sealed` or `key_id` changes, when `rejected_at` goes from null to
--    set (the CAS just refused that password — the session was earned
--    with it), and when the credentials row is deleted. That trigger
--    fires on the signed-in user's own writes, and that user has no
--    rights on `upv_sessions`, so its function is `security definer` with
--    a fixed `search_path` and no EXECUTE for `public`/`anon`/
--    `authenticated` (it is only ever called by the trigger system). The
--    pre-existing triggers on `upv_credentials` (0001's `updated_at`
--    stamp, 0010's rejected_at clear) are untouched and keep firing as
--    before, in their own phase.

-- ============================================================
-- upv_sessions: one sealed UPV session per user, service role only.
-- ============================================================

create table public.upv_sessions (
  user_id uuid primary key references auth.users (id) on delete cascade,
  sealed_session text not null,
  key_id text not null,
  saved_at timestamptz not null default now()
);

alter table public.upv_sessions enable row level security;

revoke all on table public.upv_sessions from public, anon, authenticated, service_role;
grant select, delete on table public.upv_sessions to service_role;

-- ============================================================
-- save_upv_session(): service-role only. Stores the sealed session only
-- if it was sealed alongside the credentials still stored for the user.
-- ============================================================

create or replace function public.save_upv_session(
  p_user_id uuid,
  p_credentials_sealed text,
  p_sealed_session text,
  p_key_id text
)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
begin
  -- Locking the credentials row serializes against a concurrent password
  -- change (or a rejected-mark landing): the check and the upsert below
  -- either both see the same credentials, or this blocks until the other
  -- transaction decides and then re-reads the committed row.
  perform 1
  from public.upv_credentials
  where user_id = p_user_id
    and sealed = p_credentials_sealed
    and rejected_at is null
  for update;

  if not found then
    return false;
  end if;

  insert into public.upv_sessions (user_id, sealed_session, key_id, saved_at)
  values (p_user_id, p_sealed_session, p_key_id, now())
  on conflict (user_id) do update
  set sealed_session = excluded.sealed_session,
      key_id = excluded.key_id,
      saved_at = now();

  return true;
end;
$$;

revoke all on function public.save_upv_session(uuid, text, text, text) from public, anon, authenticated;
grant execute on function public.save_upv_session(uuid, text, text, text) to service_role;

-- ============================================================
-- Stored session invalidation on credential changes. Security definer
-- (see the header): the update/delete that fires this is the signed-in
-- user's, who has no access to `upv_sessions` at all.
-- ============================================================

create or replace function public.delete_upv_session_on_credentials_change()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  if tg_op = 'DELETE' then
    delete from public.upv_sessions where user_id = old.user_id;
    return old;
  end if;

  if new.sealed is distinct from old.sealed
    or new.key_id is distinct from old.key_id
    or (old.rejected_at is null and new.rejected_at is not null) then
    delete from public.upv_sessions where user_id = new.user_id;
  end if;
  return new;
end;
$$;

revoke all on function public.delete_upv_session_on_credentials_change() from public, anon, authenticated;

drop trigger if exists upv_credentials_delete_upv_session on public.upv_credentials;

create trigger upv_credentials_delete_upv_session
  after update or delete on public.upv_credentials
  for each row
  execute function public.delete_upv_session_on_credentials_change();
