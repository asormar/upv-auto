-- Groups with a leader: the leader picks hours, and they enter the Saturday
-- booking of every member on their own.
--
-- A mistake here books hours for someone who did not want them, or shows one
-- person another's data, so the rules live in the database:
--
-- 1. One group per person. `group_members.user_id` is the primary key, so two
--    requests arriving at once cannot put anybody in two groups. The leader is
--    a member row too; `groups.leader_id` is unique and cascades from
--    `auth.users`, so a group goes with its leader.
--
-- 2. One definition of "the hours that get booked": `effective_hours()`, seen
--    from outside as `current_bookings()`. `batch_roster()`, `list_friends()`
--    and `get_group()` all read it. Group hours come first, in the group's
--    order, then the rest of the member's own; an hour in both counts once;
--    own hours are never dropped; a group hour that does not fit under the
--    UPV limit is left out until there is room. Nothing is copied into
--    `booking_queue`, so there is nothing to undo when a group hour, a
--    membership or a whole group goes away. A member without a group (or
--    with no group hour that gets in) keeps `booking_queue.bookings` as is.
--
-- 3. Saying no is sticky. `group_opt_outs` hangs off the membership, not off
--    the group's hour list: removing an hour and putting it back never signs
--    anybody up again. It also keeps a group plan B from landing someone on an
--    hour they said no to.
--
-- 4. The tables are closed (RLS, no grants). The web goes through the
--    functions below, which key on `auth.uid()` and hand out opaque member,
--    invitation and friendship ids, never user ids. The one exception is
--    `group_signals`, one row per user that the owner may read and hear about
--    over Realtime: "something you would see in get_group() changed".
--
-- Locking. Every group operation takes one advisory lock (groups are tiny and
-- rarely written, so there is no point in anything finer), then FOR KEY SHARE
-- on the `auth.users` rows of the people involved, before touching any group
-- row. An account being deleted is therefore either waited for up front or
-- waits for us; it cannot deadlock halfway. Signals and notices are written by
-- deferred triggers at commit, under a second advisory lock whose holder never
-- waits for a row (deleted accounts are skipped with SKIP LOCKED), so nothing
-- here can make an account deletion fail.
--
-- Applies on top of 0011, as a single transaction. The current code (REST on
-- `booking_queue`, `batch_roster`, `list_friends`) behaves as before for
-- everybody who is not in a group.

begin;

-- The row locks on `auth.users` need UPDATE on it. Fail now, not in use.
do $$
begin
  if not has_table_privilege(current_user, 'auth.users', 'UPDATE') then
    raise exception '% needs UPDATE on auth.users for the group row locks', current_user;
  end if;
end;
$$;

-- ============================================================
-- Tables.
-- ============================================================

create table public.groups (
  id uuid primary key default gen_random_uuid(),
  leader_id uuid not null unique references auth.users (id) on delete cascade,
  name text not null check (char_length(name) between 1 and 24 and name !~ '^\s|\s$'),
  -- Same shape as booking_queue.bookings; written only by set_group_bookings().
  bookings jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

create table public.group_members (
  user_id uuid primary key references auth.users (id) on delete cascade,
  group_id uuid not null references public.groups (id) on delete cascade,
  -- What the web sees instead of user_id.
  member_id uuid not null unique default gen_random_uuid(),
  is_leader boolean not null default false,
  -- A copy (groups are never renamed): the notice outlives the group row.
  group_name text not null,
  -- Set just before the leader's delete, so leaving and being removed differ.
  expelled boolean not null default false,
  joined_at timestamptz not null default clock_timestamp()
);

create index group_members_group_idx on public.group_members (group_id);

create table public.group_opt_outs (
  user_id uuid not null references public.group_members (user_id) on delete cascade,
  group_code text not null check (group_code ~ '^[A-Z]{3}[0-9]{3}$'),
  primary key (user_id, group_code)
);

-- Pending invitations only: answering or cancelling deletes the row, and so
-- does the end of the friendship it was sent over.
create table public.group_invitations (
  id uuid primary key default gen_random_uuid(),
  group_id uuid not null references public.groups (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  friendship_id uuid not null references public.friendships (id) on delete cascade,
  created_at timestamptz not null default clock_timestamp(),
  unique (group_id, user_id)
);

create index group_invitations_user_idx on public.group_invitations (user_id);
create index group_invitations_friendship_idx on public.group_invitations (friendship_id);

-- Invitations sent, for the hourly cap and the cooldown (as 0009 does for
-- friend requests). Keyed on the leader, so it survives deleting the group.
create table public.group_invitation_log (
  id uuid primary key default gen_random_uuid(),
  leader_id uuid not null references auth.users (id) on delete cascade,
  invitee_id uuid not null references auth.users (id) on delete cascade,
  created_at timestamptz not null default now(),
  declined_at timestamptz
);

create index group_invitation_log_leader_idx
  on public.group_invitation_log (leader_id, created_at desc);

create table public.group_signals (
  user_id uuid primary key references auth.users (id) on delete cascade,
  changed_at timestamptz not null default clock_timestamp(),
  -- "You are no longer in <name>", until dismissed or in a group again.
  notice_group_name text
);

alter table public.groups enable row level security;
alter table public.group_members enable row level security;
alter table public.group_opt_outs enable row level security;
alter table public.group_invitations enable row level security;
alter table public.group_invitation_log enable row level security;
alter table public.group_signals enable row level security;

revoke all on table
  public.groups,
  public.group_members,
  public.group_opt_outs,
  public.group_invitations,
  public.group_invitation_log,
  public.group_signals
from public, anon, authenticated;

grant select on table public.group_signals to authenticated;

create policy "group_signals select own"
  on public.group_signals for select
  to authenticated
  using (user_id = auth.uid());

alter publication supabase_realtime add table public.group_signals;

-- ============================================================
-- Effective hours.
-- ============================================================

create function public.group_max_hours()
returns int
language sql
stable
security definer
set search_path = public
as $$
  select coalesce(
    (
      select coalesce(
        (settings #>> '{limits,max_per_activity}')::int,
        (settings ->> 'max_per_activity')::int
      )
      from public.app_settings
      where id = 1
    ),
    6
  );
$$;

-- What will be booked for one person, in booking order. `from_group`: it is a
-- group hour they are going to. `own`: it is in their own queue.
create function public.effective_hours(p_user_id uuid)
returns table (
  "position" int,
  group_code text,
  alternatives jsonb,
  from_group boolean,
  own boolean
)
language sql
stable
security definer
set search_path = public
as $$
  with mine as (
    select e.b ->> 'group_code' as code,
           coalesce(e.b -> 'alternatives', '[]'::jsonb) as alts,
           e.idx
    from public.booking_queue q
    cross join lateral jsonb_array_elements(q.bookings) with ordinality as e(b, idx)
    where q.user_id = p_user_id
  ),
  -- Group hours this member has not said no to. A plan B they said no to
  -- is dropped too.
  wanted as (
    select e.b ->> 'group_code' as code,
           coalesce(
             (
               select jsonb_agg(a.v)
               from jsonb_array_elements(e.b -> 'alternatives') as a(v)
               where not exists (
                 select 1 from public.group_opt_outs o
                 where o.user_id = p_user_id and o.group_code = a.v #>> '{}'
               )
             ),
             '[]'::jsonb
           ) as alts,
           e.idx,
           exists (select 1 from mine where mine.code = e.b ->> 'group_code') as is_own
    from public.group_members m
    join public.groups g on g.id = m.group_id
    cross join lateral jsonb_array_elements(g.bookings) with ordinality as e(b, idx)
    where m.user_id = p_user_id
      and not exists (
        select 1 from public.group_opt_outs o
        where o.user_id = p_user_id and o.group_code = e.b ->> 'group_code'
      )
  ),
  -- An hour already chosen takes no extra room; the others fill what is left.
  fitted as (
    select w.*,
           w.is_own
             or count(*) filter (where not w.is_own) over (order by w.idx)
                  <= public.group_max_hours() - (select count(*) from mine) as fits
    from wanted w
  ),
  merged as (
    select 0 as part, f.idx, f.code,
           case
             when jsonb_array_length(f.alts) > 0 then f.alts
             else coalesce((select mine.alts from mine where mine.code = f.code), '[]'::jsonb)
           end as alts,
           true as from_group,
           f.is_own as own
    from fitted f
    where f.fits
    union all
    select 1, mine.idx, mine.code, mine.alts, false, true
    from mine
    where not exists (select 1 from fitted f where f.fits and f.code = mine.code)
  )
  select (row_number() over (order by m.part, m.idx))::int,
         m.code,
         case
           -- No group hour got in: own entries exactly as saved.
           when not exists (select 1 from merged x where x.from_group) then m.alts
           else coalesce(
             (
               select jsonb_agg(a.v order by a.i)
               from jsonb_array_elements(m.alts) with ordinality as a(v, i)
               where not exists (select 1 from merged p where p.code = a.v #>> '{}')
             ),
             '[]'::jsonb
           )
         end,
         m.from_group,
         m.own
  from merged m
  order by 1;
$$;

-- The same as booking_queue.bookings, for the batch (and for re-reading one
-- user just before booking).
create function public.current_bookings(p_user_id uuid)
returns jsonb
language sql
stable
security definer
set search_path = public
as $$
  with h as materialized (
    select * from public.effective_hours(p_user_id)
  )
  select case
    when exists (select 1 from h where from_group) then (
      select jsonb_agg(
        jsonb_build_object('group_code', h.group_code, 'alternatives', h.alternatives)
        order by h."position"
      )
      from h
    )
    else coalesce(
      (select q.bookings from public.booking_queue q where q.user_id = p_user_id),
      '[]'::jsonb
    )
  end;
$$;

-- As in 0010, with the effective hours, and reaching users who only have
-- group hours (no booking_queue row).
create or replace function public.batch_roster()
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
  select c.user_id, u.email, c.sealed, c.key_id, h.bookings, c.rejected_at is not null
  from public.upv_credentials c
  join auth.users u on u.id = c.user_id
  cross join lateral (select public.current_bookings(c.user_id) as bookings) h
  where jsonb_array_length(h.bookings) > 0;
$$;

-- As in 0005, with the friend's effective hours.
create or replace function public.list_friends()
returns table (
  friendship_id uuid,
  friend_alias text,
  relation text,
  group_codes text[],
  friend_avatar text
)
language sql
stable
security definer
set search_path = public
as $$
  select
    f.id,
    p.alias,
    case
      when f.status = 'accepted' then 'friend'
      when f.addressee_id = auth.uid() then 'incoming'
      else 'outgoing'
    end,
    case
      when f.status = 'accepted' then (
        select coalesce(array_agg(e.booking ->> 'group_code' order by e.idx), '{}'::text[])
        from jsonb_array_elements(public.current_bookings(p.user_id))
          with ordinality as e(booking, idx)
      )
      else '{}'::text[]
    end,
    case when f.status = 'accepted' then p.avatar else null end
  from public.friendships f
  join public.profiles p
    on p.user_id = case when f.requester_id = auth.uid() then f.addressee_id else f.requester_id end
  where auth.uid() in (f.requester_id, f.addressee_id)
  order by lower(p.alias), f.created_at;
$$;

-- ============================================================
-- Signals and notices.
-- ============================================================

-- The only writer of group_signals besides dismiss_group_notice(). Called at
-- commit. The key share lock keeps each account alive until we commit;
-- accounts being deleted are skipped instead of waited for.
create function public.group_signal(
  p_users uuid[],
  p_set_notice boolean default false,
  p_notice text default null
)
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  if p_users is null or cardinality(p_users) = 0 then
    return;
  end if;

  perform pg_advisory_xact_lock(hashtext('upv_group_signals'));

  insert into public.group_signals as s (user_id, changed_at, notice_group_name)
  select u.id, clock_timestamp(), case when p_set_notice then p_notice end
  from (
    select a.id from auth.users a
    where a.id = any (p_users)
    order by a.id
    for key share skip locked
  ) u
  on conflict (user_id) do update
  set changed_at = excluded.changed_at,
      notice_group_name = case
        when p_set_notice then excluded.notice_group_name
        else s.notice_group_name
      end;
end;
$$;

-- Everyone in the same group as this user (themselves included).
create function public.group_peers(p_user_id uuid)
returns uuid[]
language sql
stable
security definer
set search_path = public
as $$
  select coalesce(array_agg(m.user_id), '{}')
  from public.group_members me
  join public.group_members m on m.group_id = me.group_id
  where me.user_id = p_user_id;
$$;

-- Members and invitees of a group.
create function public.group_audience(p_group_id uuid)
returns uuid[]
language sql
stable
security definer
set search_path = public
as $$
  select coalesce(array_agg(x.user_id), '{}')
  from (
    select m.user_id from public.group_members m where m.group_id = p_group_id
    union
    select i.user_id from public.group_invitations i where i.group_id = p_group_id
  ) x;
$$;

-- Leaders who have this user in their friends list.
create function public.group_friend_leaders(p_user_id uuid)
returns uuid[]
language sql
stable
security definer
set search_path = public
as $$
  select coalesce(array_agg(g.leader_id), '{}')
  from public.friendships f
  join public.groups g
    on g.leader_id = case when f.requester_id = p_user_id then f.addressee_id else f.requester_id end
  where p_user_id in (f.requester_id, f.addressee_id) and f.status = 'accepted';
$$;

create function public.on_group_change()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  if tg_table_name = 'groups' then
    perform public.group_signal(public.group_audience(new.id));

  elsif tg_table_name = 'group_members' then
    if tg_op = 'INSERT' then
      perform public.group_signal(array[new.user_id], true, null);
      perform public.group_signal(
        public.group_audience(new.group_id) || public.group_friend_leaders(new.user_id)
      );
    else
      -- A notice for whoever did not choose this: removed, or the group is
      -- gone. Never for the leader.
      if not old.is_leader
        and (old.expelled or not exists (select 1 from public.groups where id = old.group_id))
      then
        perform public.group_signal(array[old.user_id], true, old.group_name);
      end if;
      perform public.group_signal(
        old.user_id
          || public.group_audience(old.group_id)
          || public.group_friend_leaders(old.user_id)
      );
    end if;

  elsif tg_table_name = 'group_invitations' then
    if tg_op = 'INSERT' then
      perform public.group_signal(
        new.user_id || array(select leader_id from public.groups where id = new.group_id)
      );
    else
      perform public.group_signal(
        old.user_id || array(select leader_id from public.groups where id = old.group_id)
      );
    end if;

  elsif tg_table_name in ('group_opt_outs', 'booking_queue') then
    perform public.group_signal(public.group_peers(
      case when tg_op = 'DELETE' then old.user_id else new.user_id end
    ));

  elsif tg_table_name = 'upv_credentials' then
    if tg_op = 'UPDATE' then
      if (old.rejected_at is null) = (new.rejected_at is null) then
        return null;
      end if;
    end if;
    perform public.group_signal(public.group_peers(
      case when tg_op = 'DELETE' then old.user_id else new.user_id end
    ));

  elsif tg_table_name = 'profiles' then
    if old.alias is distinct from new.alias or old.avatar is distinct from new.avatar then
      perform public.group_signal(
        public.group_peers(new.user_id)
          || public.group_friend_leaders(new.user_id)
          -- Invitees see the leader's alias; a leader sees their invitees'.
          || array(
               select i.user_id from public.group_invitations i
               join public.groups g on g.id = i.group_id
               where g.leader_id = new.user_id
             )
          || array(
               select g.leader_id from public.group_invitations i
               join public.groups g on g.id = i.group_id
               where i.user_id = new.user_id
             )
      );
    end if;

  elsif tg_table_name = 'friendships' then
    perform public.group_signal(array(
      select g.leader_id from public.groups g
      where g.leader_id in (
        case when tg_op = 'DELETE' then old.requester_id else new.requester_id end,
        case when tg_op = 'DELETE' then old.addressee_id else new.addressee_id end
      )
    ));
  end if;

  return null;
end;
$$;

create constraint trigger groups_signal
  after update on public.groups
  deferrable initially deferred
  for each row execute function public.on_group_change();

create constraint trigger group_members_signal
  after insert or delete on public.group_members
  deferrable initially deferred
  for each row execute function public.on_group_change();

create constraint trigger group_invitations_signal
  after insert or delete on public.group_invitations
  deferrable initially deferred
  for each row execute function public.on_group_change();

create constraint trigger group_opt_outs_signal
  after insert or delete on public.group_opt_outs
  deferrable initially deferred
  for each row execute function public.on_group_change();

create constraint trigger booking_queue_group_signal
  after insert or update or delete on public.booking_queue
  deferrable initially deferred
  for each row execute function public.on_group_change();

create constraint trigger upv_credentials_group_signal
  after insert or update or delete on public.upv_credentials
  deferrable initially deferred
  for each row execute function public.on_group_change();

create constraint trigger profiles_group_signal
  after update on public.profiles
  deferrable initially deferred
  for each row execute function public.on_group_change();

create constraint trigger friendships_group_signal
  after insert or update or delete on public.friendships
  deferrable initially deferred
  for each row execute function public.on_group_change();

-- ============================================================
-- Group operations. Errors are stable codes the client translates.
-- ============================================================

-- Serialises group operations and returns the caller.
create function public.group_begin()
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare
  v_me uuid := auth.uid();
begin
  if v_me is null then
    raise exception 'not_signed_in';
  end if;
  perform pg_advisory_xact_lock(hashtext('upv_groups'));
  return v_me;
end;
$$;

-- Holds these accounts in place until commit (waits out a deletion in
-- progress). Call it before touching group rows, then read them again.
create function public.group_lock_users(p_users uuid[])
returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  perform 1 from auth.users where id = any (p_users) order by id for key share;
end;
$$;

-- The caller's group, which they must lead.
create function public.group_led_by(p_user_id uuid)
returns public.groups
language plpgsql
security definer
set search_path = public
as $$
declare
  v_group public.groups;
begin
  select * into v_group from public.groups where leader_id = p_user_id;
  if not found then
    if exists (select 1 from public.group_members where user_id = p_user_id) then
      raise exception 'not_group_leader';
    end if;
    raise exception 'not_in_group';
  end if;
  return v_group;
end;
$$;

create function public.create_group(p_name text)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_me uuid := public.group_begin();
  v_group_id uuid;
begin
  perform public.group_lock_users(array[v_me]);

  if exists (select 1 from public.group_members where user_id = v_me) then
    raise exception 'already_in_group';
  end if;
  if p_name is null or char_length(p_name) not between 1 and 24 or p_name ~ '^\s|\s$' then
    raise exception 'invalid_group_name';
  end if;

  delete from public.group_invitations where user_id = v_me;

  insert into public.groups (leader_id, name) values (v_me, p_name) returning id into v_group_id;
  insert into public.group_members (user_id, group_id, is_leader, group_name)
  values (v_me, v_group_id, true, p_name);
end;
$$;

create function public.delete_group()
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_me uuid := public.group_begin();
  v_group public.groups;
begin
  perform public.group_lock_users(array[v_me]);
  v_group := public.group_led_by(v_me);
  delete from public.groups where id = v_group.id;
end;
$$;

create function public.invite_to_group(p_friendship_id uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  c_hourly_cap constant int := 20;
  c_cooldown constant interval := interval '24 hours';
  c_size_cap constant int := 10;
  v_me uuid := public.group_begin();
  v_group public.groups;
  v_target uuid;
  v_target_group uuid;
begin
  select case when requester_id = v_me then addressee_id else requester_id end into v_target
  from public.friendships
  where id = p_friendship_id and v_me in (requester_id, addressee_id);

  perform public.group_lock_users(array[v_me, v_target]);
  v_group := public.group_led_by(v_me);

  -- Read again: the friendship may have ended while we waited.
  perform 1 from public.friendships
    where id = p_friendship_id and v_me in (requester_id, addressee_id) and status = 'accepted'
    for key share;
  if not found then
    raise exception 'friend_not_found';
  end if;

  select group_id into v_target_group from public.group_members where user_id = v_target;
  if v_target_group = v_group.id then
    raise exception 'already_member';
  elsif v_target_group is not null then
    raise exception 'user_in_other_group';
  end if;

  if exists (
    select 1 from public.group_invitations where group_id = v_group.id and user_id = v_target
  ) then
    raise exception 'already_invited';
  end if;

  delete from public.group_invitation_log
    where leader_id = v_me and created_at < now() - interval '7 days';

  if exists (
    select 1 from public.group_invitation_log
    where leader_id = v_me and invitee_id = v_target and declined_at > now() - c_cooldown
  ) then
    raise exception 'invite_cooldown';
  end if;

  if (select count(*) from public.group_members where group_id = v_group.id)
     + (select count(*) from public.group_invitations where group_id = v_group.id)
     >= c_size_cap
  then
    raise exception 'group_full';
  end if;

  if (
    select count(*) from public.group_invitation_log
    where leader_id = v_me and created_at > now() - interval '1 hour'
  ) >= c_hourly_cap then
    raise exception 'invite_rate_limited';
  end if;

  insert into public.group_invitations (group_id, user_id, friendship_id)
  values (v_group.id, v_target, p_friendship_id);
  insert into public.group_invitation_log (leader_id, invitee_id) values (v_me, v_target);
end;
$$;

create function public.cancel_group_invitation(p_invitation_id uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_me uuid := public.group_begin();
  v_group public.groups;
  v_target uuid;
begin
  select i.user_id into v_target
  from public.group_invitations i
  join public.groups g on g.id = i.group_id
  where i.id = p_invitation_id and g.leader_id = v_me;

  perform public.group_lock_users(array[v_me, v_target]);
  v_group := public.group_led_by(v_me);

  delete from public.group_invitations where id = p_invitation_id and group_id = v_group.id;
  if not found then
    raise exception 'invitation_not_found';
  end if;
end;
$$;

create function public.respond_group_invitation(p_invitation_id uuid, p_accept boolean)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_me uuid := public.group_begin();
  v_leader uuid;
  v_group public.groups;
  v_friendship uuid;
begin
  if p_accept is null then
    raise exception 'invalid_request';
  end if;

  select g.leader_id into v_leader
  from public.group_invitations i
  join public.groups g on g.id = i.group_id
  where i.id = p_invitation_id and i.user_id = v_me;

  perform public.group_lock_users(array[v_me, v_leader]);

  select g.* into v_group
  from public.group_invitations i
  join public.groups g on g.id = i.group_id
  where i.id = p_invitation_id and i.user_id = v_me;
  if not found then
    raise exception 'invitation_not_found';
  end if;

  if not p_accept then
    delete from public.group_invitations where id = p_invitation_id;
    update public.group_invitation_log set declined_at = now()
      where leader_id = v_group.leader_id and invitee_id = v_me and declined_at is null;
    return;
  end if;

  select friendship_id into v_friendship
  from public.group_invitations where id = p_invitation_id;
  perform 1 from public.friendships where id = v_friendship and status = 'accepted' for key share;
  if not found then
    raise exception 'invitation_not_found';
  end if;

  if exists (select 1 from public.group_members where user_id = v_me) then
    raise exception 'already_in_group';
  end if;
  if (select count(*) from public.group_members where group_id = v_group.id) >= 10 then
    raise exception 'group_full';
  end if;

  -- This one and every other invitation waiting for me.
  delete from public.group_invitations where user_id = v_me;
  insert into public.group_members (user_id, group_id, group_name)
  values (v_me, v_group.id, v_group.name);
end;
$$;

create function public.leave_group()
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_me uuid := public.group_begin();
  v_leader uuid;
begin
  select g.leader_id into v_leader
  from public.group_members m
  join public.groups g on g.id = m.group_id
  where m.user_id = v_me;

  perform public.group_lock_users(array[v_me, v_leader]);

  if v_leader = v_me then
    raise exception 'leader_cannot_leave';
  end if;
  delete from public.group_members where user_id = v_me and not is_leader;
  if not found then
    raise exception 'not_in_group';
  end if;
end;
$$;

create function public.remove_group_member(p_member_id uuid)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_me uuid := public.group_begin();
  v_group public.groups;
  v_target uuid;
begin
  select m.user_id into v_target
  from public.group_members m
  join public.groups g on g.id = m.group_id
  where m.member_id = p_member_id and g.leader_id = v_me;

  perform public.group_lock_users(array[v_me, v_target]);
  v_group := public.group_led_by(v_me);

  select user_id into v_target
  from public.group_members
  where member_id = p_member_id and group_id = v_group.id;
  if not found then
    raise exception 'member_not_found';
  end if;
  if v_target = v_me then
    raise exception 'cannot_remove_self';
  end if;

  update public.group_members set expelled = true where user_id = v_target;
  delete from public.group_members where user_id = v_target;
end;
$$;

-- Replaces the group's whole list. Same shape, size and maximum as
-- validate_queue(), at most one plan B per hour. A plan B that is itself one
-- of the group's hours is dropped.
create function public.set_group_bookings(p_bookings jsonb)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  c_code constant text := '^[A-Z]{3}[0-9]{3}$';
  v_me uuid := public.group_begin();
  v_group public.groups;
  v_booking jsonb;
  v_alts jsonb;
  v_seen text[] := '{}';
  v_clean jsonb := '[]'::jsonb;
begin
  perform public.group_lock_users(array[v_me]);
  v_group := public.group_led_by(v_me);

  if p_bookings is null or jsonb_typeof(p_bookings) <> 'array' then
    raise exception 'invalid_bookings';
  end if;
  if pg_column_size(p_bookings) > 16384 then
    raise exception 'bookings_too_large';
  end if;
  if jsonb_array_length(p_bookings) > public.group_max_hours() then
    raise exception 'too_many_bookings';
  end if;

  for v_booking in select * from jsonb_array_elements(p_bookings)
  loop
    if jsonb_typeof(v_booking) <> 'object'
      or jsonb_typeof(v_booking -> 'group_code') is distinct from 'string'
      or v_booking ->> 'group_code' !~ c_code
    then
      raise exception 'invalid_group_code';
    end if;
    if v_booking ->> 'group_code' = any (v_seen) then
      raise exception 'duplicate_group_code';
    end if;
    v_seen := array_append(v_seen, v_booking ->> 'group_code');

    v_alts := coalesce(v_booking -> 'alternatives', '[]'::jsonb);
    if jsonb_typeof(v_alts) <> 'array' then
      raise exception 'invalid_bookings';
    end if;
    if jsonb_array_length(v_alts) > 1 then
      raise exception 'too_many_alternatives';
    end if;
    if jsonb_array_length(v_alts) = 1
      and (jsonb_typeof(v_alts -> 0) <> 'string' or v_alts ->> 0 !~ c_code)
    then
      raise exception 'invalid_group_code';
    end if;
  end loop;

  select coalesce(
      jsonb_agg(
        jsonb_build_object(
          'group_code', e.b ->> 'group_code',
          'alternatives', case
            when e.b -> 'alternatives' ->> 0 = any (v_seen) then '[]'::jsonb
            else coalesce(e.b -> 'alternatives', '[]'::jsonb)
          end
        )
        order by e.idx
      ),
      '[]'::jsonb
    )
    into v_clean
    from jsonb_array_elements(p_bookings) with ordinality as e(b, idx);

  update public.groups set bookings = v_clean where id = v_group.id;
end;
$$;

-- Say no to one of the group's hours (p_going false), or yes again. Saying no
-- also takes the hour out of the caller's own queue, in this transaction.
create function public.set_group_hour(p_group_code text, p_going boolean)
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_me uuid := public.group_begin();
  v_leader uuid;
  v_group public.groups;
begin
  if p_going is null then
    raise exception 'invalid_request';
  end if;

  select g.leader_id into v_leader
  from public.group_members m
  join public.groups g on g.id = m.group_id
  where m.user_id = v_me;

  perform public.group_lock_users(array[v_me, v_leader]);

  select g.* into v_group
  from public.group_members m
  join public.groups g on g.id = m.group_id
  where m.user_id = v_me;
  if not found then
    raise exception 'not_in_group';
  end if;

  if p_going then
    delete from public.group_opt_outs where user_id = v_me and group_code = p_group_code;
    return;
  end if;

  if not exists (
    select 1 from jsonb_array_elements(v_group.bookings) as e(b)
    where e.b ->> 'group_code' = p_group_code
  ) then
    raise exception 'hour_not_in_group';
  end if;

  insert into public.group_opt_outs (user_id, group_code)
  values (v_me, p_group_code)
  on conflict do nothing;

  update public.booking_queue q
  set bookings = coalesce(
    (
      select jsonb_agg(e.b order by e.idx)
      from jsonb_array_elements(q.bookings) with ordinality as e(b, idx)
      where e.b ->> 'group_code' <> p_group_code
    ),
    '[]'::jsonb
  )
  where q.user_id = v_me
    and exists (
      select 1 from jsonb_array_elements(q.bookings) as e(b)
      where e.b ->> 'group_code' = p_group_code
    );
end;
$$;

create function public.dismiss_group_notice()
returns void
language plpgsql
security definer
set search_path = public
as $$
declare
  v_me uuid := auth.uid();
begin
  if v_me is null then
    raise exception 'not_signed_in';
  end if;
  perform pg_advisory_xact_lock(hashtext('upv_group_signals'));
  update public.group_signals
    set notice_group_name = null, changed_at = clock_timestamp()
    where user_id = v_me and notice_group_name is not null;
end;
$$;

-- Everything the web draws about groups, in one call.
create function public.get_group()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $$
declare
  v_me uuid := auth.uid();
  v_group public.groups;
  v_leader boolean := false;
  v_members jsonb;
  v_hours jsonb;
  v_sent jsonb;
  v_friends jsonb;
  v_result jsonb := null;
  v_no_room jsonb := '[]'::jsonb;
begin
  if v_me is null then
    raise exception 'not_signed_in';
  end if;

  select g.* into v_group
  from public.group_members m
  join public.groups g on g.id = m.group_id
  where m.user_id = v_me;

  if found then
    v_leader := v_group.leader_id = v_me;

    select jsonb_agg(
        jsonb_build_object(
          'id', m.member_id,
          'alias', p.alias,
          'avatar', p.avatar,
          'is_me', m.user_id = v_me,
          'is_leader', m.is_leader
        )
        order by m.is_leader desc, m.joined_at, m.member_id
      )
      into v_members
      from public.group_members m
      join public.profiles p on p.user_id = m.user_id
      where m.group_id = v_group.id;

    -- One row per (hour, member), with why they are not going (null: going).
    -- Order of precedence: said no, cannot book, no room.
    with member as materialized (
      select m.user_id, m.member_id, m.is_leader, m.joined_at,
             c.user_id is null as no_credentials,
             c.rejected_at is not null as rejected,
             array(select h.group_code from public.effective_hours(m.user_id) h) as booked
      from public.group_members m
      left join public.upv_credentials c on c.user_id = m.user_id
      where m.group_id = v_group.id
    ),
    cell as (
      select e.idx, e.b, m.*,
             case
               when o.user_id is not null then 'opted_out'
               when m.no_credentials or m.rejected then
                 case
                   when m.user_id <> v_me then 'cannot_book'
                   when m.no_credentials then 'no_credentials'
                   else 'credentials_rejected'
                 end
               when not (e.b ->> 'group_code' = any (m.booked)) then 'full'
             end as reason
      from jsonb_array_elements(v_group.bookings) with ordinality as e(b, idx)
      cross join member m
      left join public.group_opt_outs o
        on o.user_id = m.user_id and o.group_code = e.b ->> 'group_code'
    )
    select jsonb_agg(h.hour order by h.idx)
      into v_hours
      from (
        select cell.idx,
               jsonb_build_object(
                 'group_code', cell.b ->> 'group_code',
                 'alternatives', cell.b -> 'alternatives',
                 'going', coalesce(
                   jsonb_agg(
                     cell.member_id
                     order by cell.is_leader desc, cell.joined_at, cell.member_id
                   ) filter (where cell.reason is null),
                   '[]'::jsonb
                 ),
                 -- Others' reasons are for the leader only. Member order, so
                 -- the order says nothing either.
                 'not_going', coalesce(
                   jsonb_agg(
                     jsonb_build_object(
                       'member_id', cell.member_id,
                       'reason', case
                         when v_leader or cell.user_id = v_me then cell.reason
                       end
                     )
                     order by cell.is_leader desc, cell.joined_at, cell.member_id
                   ) filter (where cell.reason is not null),
                   '[]'::jsonb
                 )
               ) as hour
        from cell
        group by cell.idx, cell.b
      ) h;

    -- My group hours left out for lack of room, whatever else applies.
    select coalesce(jsonb_agg(e.b ->> 'group_code' order by e.idx), '[]'::jsonb)
      into v_no_room
      from jsonb_array_elements(v_group.bookings) with ordinality as e(b, idx)
      where not exists (
          select 1 from public.group_opt_outs o
          where o.user_id = v_me and o.group_code = e.b ->> 'group_code'
        )
        and not exists (
          select 1 from public.effective_hours(v_me) h where h.group_code = e.b ->> 'group_code'
        );

    if v_leader then
      select coalesce(
          jsonb_agg(
            jsonb_build_object('id', i.id, 'alias', p.alias, 'avatar', p.avatar)
            order by i.created_at
          ),
          '[]'::jsonb
        )
        into v_sent
        from public.group_invitations i
        join public.profiles p on p.user_id = i.user_id
        where i.group_id = v_group.id;

      select coalesce(
          jsonb_agg(
            jsonb_build_object(
              'friendship_id', f.id,
              'alias', p.alias,
              'avatar', p.avatar,
              'status', case
                when m.group_id = v_group.id then 'member'
                when m.group_id is not null then 'in_other_group'
                when exists (
                  select 1 from public.group_invitations i
                  where i.group_id = v_group.id and i.user_id = p.user_id
                ) then 'invited'
                else 'can_invite'
              end
            )
            order by lower(p.alias), f.created_at
          ),
          '[]'::jsonb
        )
        into v_friends
        from public.friendships f
        join public.profiles p
          on p.user_id = case when f.requester_id = v_me then f.addressee_id else f.requester_id end
        left join public.group_members m on m.user_id = p.user_id
        where v_me in (f.requester_id, f.addressee_id) and f.status = 'accepted';
    end if;

    v_result := jsonb_build_object(
      'id', v_group.id,
      'name', v_group.name,
      'is_leader', v_leader,
      'leader_alias', (select alias from public.profiles where user_id = v_group.leader_id),
      'max_hours', public.group_max_hours(),
      'members', v_members,
      'hours', coalesce(v_hours, '[]'::jsonb),
      'invitations', v_sent,
      'friends', v_friends
    );
  end if;

  return jsonb_build_object(
    'group', v_result,
    'invitations', (
      select coalesce(
        jsonb_agg(
          jsonb_build_object(
            'id', i.id,
            'group_name', g.name,
            'leader_alias', p.alias,
            'hours', g.bookings,
            'member_count',
              (select count(*) from public.group_members m where m.group_id = g.id)
          )
          order by i.created_at
        ),
        '[]'::jsonb
      )
      from public.group_invitations i
      join public.groups g on g.id = i.group_id
      join public.profiles p on p.user_id = g.leader_id
      join public.friendships f on f.id = i.friendship_id and f.status = 'accepted'
      where i.user_id = v_me
    ),
    'notice', (
      select jsonb_build_object('group_name', s.notice_group_name)
      from public.group_signals s
      where s.user_id = v_me and s.notice_group_name is not null
    ),
    'my_hours', (
      select coalesce(
        jsonb_agg(
          jsonb_build_object(
            'group_code', h.group_code,
            'alternatives', h.alternatives,
            'from_group', h.from_group,
            'own', h.own
          )
          order by h."position"
        ),
        '[]'::jsonb
      )
      from public.effective_hours(v_me) h
    ),
    'my_no_room', v_no_room
  );
end;
$$;

-- ============================================================
-- Permissions. Supabase grants EXECUTE on every new function to anon and
-- authenticated directly (see 0007), so revoke from all of them and grant
-- back only what is needed.
-- ============================================================

revoke all on function
  public.group_max_hours(),
  public.effective_hours(uuid),
  public.current_bookings(uuid),
  public.batch_roster(),
  public.list_friends(),
  public.group_signal(uuid[], boolean, text),
  public.group_peers(uuid),
  public.group_audience(uuid),
  public.group_friend_leaders(uuid),
  public.on_group_change(),
  public.group_begin(),
  public.group_lock_users(uuid[]),
  public.group_led_by(uuid),
  public.create_group(text),
  public.delete_group(),
  public.invite_to_group(uuid),
  public.cancel_group_invitation(uuid),
  public.respond_group_invitation(uuid, boolean),
  public.leave_group(),
  public.remove_group_member(uuid),
  public.set_group_bookings(jsonb),
  public.set_group_hour(text, boolean),
  public.dismiss_group_notice(),
  public.get_group()
from public, anon, authenticated, service_role;

grant execute on function public.current_bookings(uuid), public.batch_roster() to service_role;

grant execute on function
  public.list_friends(),
  public.create_group(text),
  public.delete_group(),
  public.invite_to_group(uuid),
  public.cancel_group_invitation(uuid),
  public.respond_group_invitation(uuid, boolean),
  public.leave_group(),
  public.remove_group_member(uuid),
  public.set_group_bookings(jsonb),
  public.set_group_hour(text, boolean),
  public.dismiss_group_notice(),
  public.get_group()
to authenticated;

notify pgrst, 'reload schema';

commit;
