-- Stop resending a UPV password the CAS has already rejected.
--
-- A rejected password kept being sent again: every Saturday's `book-all`
-- run and every schedule refresh tried the same sealed credentials the CAS
-- had refused the week before (1 user on 2026-11-28, 2 on 2026-12-05).
-- Repeated failed logins from the runner's IP are how accounts — and the
-- service IP — get locked out by UPV, so a rejection is now sticky:
--
-- 1. `upv_credentials.rejected_at` records when the CAS rejected the stored
--    password (null = not rejected). A trigger clears it whenever `sealed`
--    or `key_id` change — the web saves new credentials with an upsert of
--    `{user_id, sealed, key_id}` and `sealed` changes on every save — and on
--    insert. When they do not change, only the service role may move
--    `rejected_at`; for anyone else the old value is restored, so the
--    signed-in user cannot clear (or set) the mark themselves. Supabase
--    exposes the JWT role as `auth.role()`; that reads the request's
--    claims, not `current_user`, so it still says `service_role` inside the
--    security definer `mark_credentials_rejected()` below. The pre-existing
--    `upv_credentials_touch_updated_at` trigger is untouched: it only stamps
--    `updated_at`, this one only ever touches `rejected_at`.
--
-- 2. `mark_credentials_rejected(p_user_id, p_sealed)` (service role only)
--    stamps `rejected_at = now()` only while the row still holds that exact
--    `sealed`: if the user has already saved a new password, nothing is
--    marked and it returns false. The batch and refresh runners call it when
--    the CAS rejects a login.
--
-- 3. `batch_roster()` also returns `credentials_rejected`, so the Saturday
--    batch can skip the login entirely (recorded as a `credentials_rejected`
--    batch result — a new admitted `batch_results.status`).
--
-- 4. `claim_refresh()` (copied from 0008, unchanged except for this gate):
--    with `rejected_at` set, a 'signin' claim returns nothing and a 'manual'
--    claim raises `credentials_rejected` (the refresh Edge Function answers
--    409 and the web shows its existing sentence). A 'credentials' claim —
--    the re-check right after the user saves a new password, which clears
--    the mark via the trigger — proceeds exactly as before.

-- ============================================================
-- upv_credentials.rejected_at, and the trigger that clears it when the
-- stored credentials change.
-- ============================================================

alter table public.upv_credentials
  add column if not exists rejected_at timestamptz;

create or replace function public.upv_credentials_clear_rejected_at()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  if tg_op = 'INSERT' then
    new.rejected_at := null;
  elsif new.sealed is distinct from old.sealed
    or new.key_id is distinct from old.key_id then
    new.rejected_at := null;
  elsif auth.role() is distinct from 'service_role' then
    new.rejected_at := old.rejected_at;
  end if;
  return new;
end;
$$;

drop trigger if exists upv_credentials_rejected_at on public.upv_credentials;

create trigger upv_credentials_rejected_at
  before insert or update on public.upv_credentials
  for each row
  execute function public.upv_credentials_clear_rejected_at();

-- ============================================================
-- mark_credentials_rejected(): service-role only. Marks the stored
-- credentials rejected only if they are still the very ones the CAS
-- refused; a password the user saved in the meantime is left alone.
-- ============================================================

create or replace function public.mark_credentials_rejected(p_user_id uuid, p_sealed text)
returns boolean
language plpgsql
security definer
set search_path = public
as $$
declare
  v_marked int;
begin
  update public.upv_credentials
  set rejected_at = now()
  where user_id = p_user_id
    and sealed = p_sealed;

  get diagnostics v_marked = row_count;
  return v_marked > 0;
end;
$$;

revoke all on function public.mark_credentials_rejected(uuid, text) from public, anon, authenticated;
grant execute on function public.mark_credentials_rejected(uuid, text) to service_role;

-- ============================================================
-- batch_roster(): as in 0001 (service role only, hardened as in 0007),
-- plus `credentials_rejected`. Changing the output columns requires a
-- drop + create.
-- ============================================================

drop function if exists public.batch_roster();

create function public.batch_roster()
returns table (
  user_id uuid,
  email text,
  sealed text,
  key_id text,
  bookings jsonb,
  credentials_rejected boolean
)
language sql
security definer
set search_path = public
as $$
  select q.user_id, u.email, c.sealed, c.key_id, q.bookings, c.rejected_at is not null
  from public.booking_queue q
  join auth.users u on u.id = q.user_id
  join public.upv_credentials c on c.user_id = q.user_id
  where jsonb_array_length(q.bookings) > 0;
$$;

revoke all on function public.batch_roster() from public, anon, authenticated;
grant execute on function public.batch_roster() to service_role;

-- ============================================================
-- batch_results: admit the skipped-user outcome recorded by `book-all`.
-- ============================================================

alter table public.batch_results
  drop constraint if exists batch_results_status_check;

alter table public.batch_results
  add constraint batch_results_status_check
  check (status in ('booked', 'incomplete', 'credentials_unavailable', 'error', 'credentials_rejected'));

-- ============================================================
-- claim_refresh(): the 0008 version, with the rejected-credentials gate
-- added after the stored-credentials check. Everything else — signature,
-- security definer, search_path, the advisory lock, the 15-minute expiry,
-- pending reuse, the caps and throttles, and "dispatch = true only for a
-- newly inserted row" — is exactly as in 0008.
-- ============================================================

create or replace function public.claim_refresh(p_trigger text)
returns table (id uuid, dispatch boolean)
language plpgsql
security definer
set search_path = public
as $$
declare
  v_user_id uuid := auth.uid();
  v_now timestamptz := now();
  v_pending public.refresh_requests;
  v_last_attempt timestamptz;
  v_total_today int;
  v_manual_recent int;
  v_manual_today int;
  v_credentials_today int;
  v_rejected_at timestamptz;
  v_result public.refresh_requests;
begin
  if v_user_id is null then
    raise exception 'claim_refresh requires an authenticated user';
  end if;

  if p_trigger not in ('signin', 'manual', 'credentials') then
    raise exception 'invalid trigger: %', p_trigger;
  end if;

  perform pg_advisory_xact_lock(hashtext(v_user_id::text));

  -- Stale pending requests stop blocking new ones after 15 minutes.
  update public.refresh_requests
  set status = 'failed', error_code = 'expired', finished_at = v_now
  where user_id = v_user_id
    and status = 'pending'
    and created_at < v_now - interval '15 minutes';

  select * into v_pending
  from public.refresh_requests
  where user_id = v_user_id and status = 'pending'
  order by created_at desc
  limit 1;

  if found then
    -- Already being processed: keep the pending state, dispatch nothing.
    return query select v_pending.id, false;
    return;
  end if;

  -- Without stored credentials a run has nothing to unseal and can only fail.
  -- The same goes for stored credentials the CAS already rejected
  -- (`rejected_at`): sending them again only piles up failed logins. A
  -- 'signin' claim quietly gets nothing, a 'manual' one raises
  -- 'credentials_rejected' so the caller can say why, and a 'credentials'
  -- claim (the user just saved new credentials, which cleared the mark)
  -- falls through as before.
  select rejected_at into v_rejected_at
  from public.upv_credentials
  where user_id = v_user_id;
  if not found then
    return;
  end if;

  if v_rejected_at is not null and p_trigger <> 'credentials' then
    if p_trigger = 'manual' then
      raise exception 'credentials_rejected';
    end if;
    return;
  end if;

  if p_trigger <> 'credentials' then
    select count(*) into v_total_today
    from public.refresh_requests
    where user_id = v_user_id
      and created_at > v_now - interval '1 day';

    if v_total_today >= 12 then
      return;
    end if;
  end if;

  if p_trigger = 'signin' then
    -- The last refresh that really ran against UPV, successful or not. One
    -- that never got there ('expired', 'dispatch_failed') does not count.
    select max(coalesce(finished_at, created_at)) into v_last_attempt
    from public.refresh_requests
    where user_id = v_user_id
      and (
        status = 'done'
        or (status = 'failed' and coalesce(error_code, '') not in ('expired', 'dispatch_failed'))
      );

    if v_last_attempt is not null and v_last_attempt > v_now - interval '6 hours' then
      return;
    end if;
  elsif p_trigger = 'credentials' then
    select count(*) into v_credentials_today
    from public.refresh_requests
    where user_id = v_user_id
      and trigger = 'credentials'
      and created_at > v_now - interval '1 day';

    if v_credentials_today >= 10 then
      return;
    end if;
  else
    select count(*) into v_manual_recent
    from public.refresh_requests
    where user_id = v_user_id
      and trigger = 'manual'
      and created_at > v_now - interval '5 minutes';

    if v_manual_recent > 0 then
      return;
    end if;

    select count(*) into v_manual_today
    from public.refresh_requests
    where user_id = v_user_id
      and trigger = 'manual'
      and created_at > v_now - interval '1 day';

    if v_manual_today >= 10 then
      return;
    end if;
  end if;

  insert into public.refresh_requests (user_id, trigger, status)
  values (v_user_id, p_trigger, 'pending')
  returning * into v_result;

  return query select v_result.id, true;
end;
$$;

revoke all on function public.claim_refresh(text) from public, anon;
grant execute on function public.claim_refresh(text) to authenticated, service_role;
