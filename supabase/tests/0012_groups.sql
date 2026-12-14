-- Checks for 0012_groups.sql. Run on a throwaway database (prologue.sql plus
-- 0001..0012), as a superuser: `node supabase/tests/run.mjs`.
--
-- Each chunk between `-- @commit` lines is its own transaction, so deferred
-- triggers (signals and notices) really fire between them. Checks do not
-- stop the run: they land in test.results.

create schema test;
grant usage on schema test to anon, authenticated, service_role, supabase_auth_admin;

create table test.results (n serial, area text, name text, ok boolean, detail text);
create table test.memo (k text primary key, v text);

create function test.eq(p_area text, p_name text, p_got text, p_want text) returns void
language sql as $$
  insert into test.results (area, name, ok, detail)
  values (p_area, p_name, p_got is not distinct from p_want,
          case when p_got is distinct from p_want
               then format('got %s, want %s', p_got, p_want) end);
$$;

create function test.u(p_name text) returns uuid language sql immutable
as $$ select md5(p_name)::uuid $$;

-- Runs a one-value statement as a role and user. Errors come back as text.
create function test.run(p_role text, p_uid uuid, p_sql text) returns text
language plpgsql as $$
declare v text;
begin
  perform set_config('request.jwt.claim.sub', coalesce(p_uid::text, ''), true);
  perform set_config('request.jwt.claim.role', p_role, true);
  begin
    execute format('set local role %I', p_role);
    execute p_sql into v;
    set local role none;
  exception when others then
    return 'ERR ' || sqlerrm;
  end;
  perform set_config('request.jwt.claim.sub', '', true);
  return coalesce(v, 'null');
end;
$$;

create function test.call(p_name text, p_sql text) returns text language sql
as $$ select test.run('authenticated', test.u(p_name), p_sql) $$;

-- A user with credentials and an alias equal to the name.
create function test.mk(p_name text, p_creds boolean default true) returns void
language plpgsql as $$
begin
  insert into auth.users (id, email) values (test.u(p_name), p_name || '@x.test');
  update public.profiles set alias = p_name where user_id = test.u(p_name);
  if p_creds then
    insert into public.upv_credentials (user_id, sealed, key_id)
    values (test.u(p_name), 's-' || p_name, 'k');
  end if;
end;
$$;

create function test.befriend(a text, b text) returns uuid language sql as $$
  insert into public.friendships (requester_id, addressee_id, status)
  values (test.u(a), test.u(b), 'accepted') returning id;
$$;

create function test.fid(a text, b text) returns uuid language sql as $$
  select id from public.friendships
  where (requester_id = test.u(a) and addressee_id = test.u(b))
     or (requester_id = test.u(b) and addressee_id = test.u(a));
$$;

create function test.j(variadic p_codes text[]) returns jsonb language sql as $$
  select coalesce(
    jsonb_agg(jsonb_build_object(
      'group_code', split_part(c, ':', 1),
      'alternatives', case when split_part(c, ':', 2) = '' then '[]'::jsonb
                           else to_jsonb(string_to_array(split_part(c, ':', 2), ',')) end
    ) order by i), '[]'::jsonb)
  from unnest(p_codes) with ordinality as x(c, i);
$$;

-- 'AAA001 BBB002:CCC003' <-> booking list.
create function test.show(p jsonb) returns text language sql as $$
  select coalesce(string_agg(
    (b ->> 'group_code') || coalesce(':' || (
      select string_agg(a, ',') from jsonb_array_elements_text(b -> 'alternatives') a), ''),
    ' ' order by i), '')
  from jsonb_array_elements(p) with ordinality as x(b, i);
$$;

create function test.eff(p_name text) returns text language sql
as $$ select test.show(public.current_bookings(test.u(p_name))) $$;

create function test.queue(p_name text) returns text language sql as $$
  select test.show(bookings) from public.booking_queue where user_id = test.u(p_name)
$$;

create function test.own(p_name text, variadic p_codes text[]) returns void language sql as $$
  insert into public.booking_queue (user_id, bookings) values (test.u(p_name), test.j(variadic p_codes))
  on conflict (user_id) do update set bookings = excluded.bookings;
$$;

create function test.set_hours(p_leader text, variadic p_codes text[]) returns text
language sql as $$
  select test.call(p_leader,
    format('select public.set_group_bookings(%L::jsonb)', test.j(variadic p_codes)))
$$;

create function test.gg(p_name text) returns jsonb language sql
as $$ select test.call(p_name, 'select public.get_group()')::jsonb $$;

create function test.mid(p_name text) returns uuid language sql
as $$ select member_id from public.group_members where user_id = test.u(p_name) $$;

create function test.inv(p_leader text, p_name text) returns uuid language sql as $$
  select i.id from public.group_invitations i join public.groups g on g.id = i.group_id
  where g.leader_id = test.u(p_leader) and i.user_id = test.u(p_name)
$$;

create function test.invite(p_leader text, p_name text) returns text language sql as $$
  select test.call(p_leader,
    format('select public.invite_to_group(%L)', test.fid(p_leader, p_name)))
$$;

create function test.accept(p_leader text, p_name text, p_accept boolean default true)
returns text language sql as $$
  select test.call(p_name, format('select public.respond_group_invitation(%L, %L)',
    test.inv(p_leader, p_name), p_accept))
$$;

create function test.hour_of(p_name text, p_code text, p_going boolean) returns text
language sql as $$
  select test.call(p_name, format('select public.set_group_hour(%L, %L)', p_code, p_going))
$$;

-- Why p_who is (not) going to p_code, as p_viewer sees it.
create function test.why(p_viewer text, p_who text, p_code text) returns text
language sql as $$
  with h as (
    select e from jsonb_array_elements(test.gg(p_viewer) #> '{group,hours}') e
    where e ->> 'group_code' = p_code
  )
  select case
    when (select e -> 'going' from h) ? test.mid(p_who)::text then 'going'
    else (
      select coalesce(n ->> 'reason', 'hidden') from h, jsonb_array_elements(h.e -> 'not_going') n
      where n ->> 'member_id' = test.mid(p_who)::text
    )
  end
$$;

create function test.notice(p_name text) returns text language sql
as $$ select coalesce(test.gg(p_name) #>> '{notice,group_name}', 'none') $$;

create function test.delete_account(p_name text) returns text language sql as $$
  select test.run('supabase_auth_admin', null, format(
    'with d as (delete from auth.users where id = %L returning 1) select count(*) from d',
    test.u(p_name)))
$$;

-- @commit
-- ============================================================
-- World: marta leads; leo, sara, nico, ivan are friends; pau has another
-- group; zoe is a stranger.
-- ============================================================

select test.mk(n) from unnest(array['marta','leo','sara','nico','ivan','pau','zoe']) n;
select test.befriend('marta', n) from unnest(array['leo','sara','nico','ivan','pau']) n;
select test.befriend('leo', 'nico');

select test.eq('contract', 'no group: get_group',
  test.gg('marta')::text,
  '{"group": null, "notice": null, "my_hours": [], "my_no_room": [], "invitations": []}');

select test.eq('1 one group', 'bad name: ' || coalesce(quote_literal(n), 'null'),
  test.call('marta', format('select public.create_group(%L)', n)), 'ERR invalid_group_name')
from unnest(array['', ' a', 'a ', '   ', E'a\t', repeat('x', 25), null]) n;

select test.eq('1 one group', 'create', test.call('marta', 'select public.create_group(''Tarde'')'), '');
select test.eq('1 one group', 'create twice',
  test.call('marta', 'select public.create_group(''Otra'')'), 'ERR already_in_group');
select test.eq('1 one group', 'pau creates', test.call('pau', 'select public.create_group(''Pau'')'), '');
select test.eq('1 one group', 'invite someone in another group',
  test.invite('marta', 'pau'), 'ERR user_in_other_group');

-- @commit
-- ============================================================
-- Friends only; inviting enters nothing.
-- ============================================================

insert into public.friendships (requester_id, addressee_id) values (test.u('marta'), test.u('zoe'));
select test.eq('2 friends only', 'pending friendship', test.invite('marta', 'zoe'), 'ERR friend_not_found');
select test.eq('2 friends only', 'somebody else''s friendship',
  test.call('marta', format('select public.invite_to_group(%L)', test.fid('leo', 'nico'))),
  'ERR friend_not_found');
delete from public.friendships where id = test.fid('marta', 'zoe');

select test.set_hours('marta', 'GRP001:GRP009', 'GRP002');
select test.own('leo', 'OWN001:OWN009');
insert into test.memo values ('leo_before', test.eff('leo'));

select test.eq('2 friends only', 'invite ' || n, test.invite('marta', n), '')
from unnest(array['leo','sara','nico','ivan']) n;
select test.eq('3 consent', 'invited: hours unchanged', test.eff('leo'), (select v from test.memo where k = 'leo_before'));
select test.eq('3 consent', 'invited, no queue: nothing', test.eff('sara'), '');
select test.eq('3 consent', 'batch_roster: only leader and own queue',
  (select string_agg(email, ',' order by email) from public.batch_roster()),
  'leo@x.test,marta@x.test');
select test.eq('abuse', 'invite twice', test.invite('marta', 'leo'), 'ERR already_invited');
select test.eq('contract', 'invitation shown',
  (test.gg('leo') -> 'invitations' -> 0) - 'id' || '{}'::jsonb #>> '{}',
  '{"hours": [{"group_code": "GRP001", "alternatives": ["GRP009"]}, {"group_code": "GRP002", "alternatives": []}], "group_name": "Tarde", "leader_alias": "marta", "member_count": 1}');

-- @commit
select test.eq('3 consent', 'accept ' || n, test.accept('marta', n), '')
from unnest(array['leo','sara','nico','ivan']) n;

-- @commit
select test.eq('3 consent', 'accepted: group hours first, own after', test.eff('leo'),
  'GRP001:GRP009 GRP002 OWN001:OWN009');
select test.eq('contract', 'group-only user in batch_roster',
  (select test.show(bookings) from public.batch_roster() where email = 'sara@x.test'),
  'GRP001:GRP009 GRP002');
select test.eq('contract', 'list_friends shows effective codes',
  test.call('nico', 'select group_codes::text from public.list_friends() where friend_alias = ''leo'''),
  '{GRP001,GRP002,OWN001}');
select test.eq('1 one group', 'accepted member cannot create',
  test.call('leo', 'select public.create_group(''x'')'), 'ERR already_in_group');
select test.eq('1 one group', 'leader cannot leave',
  test.call('marta', 'select public.leave_group()'), 'ERR leader_cannot_leave');
select test.eq('1 one group', 'database refuses a second membership',
  test.run('sb_postgres', null, format(
    'with i as (insert into public.group_members (user_id, group_id, group_name)
       select %L, id, name from public.groups where leader_id = %L returning 1)
     select count(*) from i', test.u('leo'), test.u('pau'))),
  'ERR duplicate key value violates unique constraint "group_members_pkey"');

-- Unfriending later removes nobody.
delete from public.friendships where id = test.fid('marta', 'ivan');
select test.eq('2 friends only', 'unfriend keeps the member', test.eff('ivan'), 'GRP001:GRP009 GRP002');
select test.befriend('marta', 'ivan');

-- @commit
-- ============================================================
-- Room: 5+1, 6+1, and the hour that walks in when room appears.
-- ============================================================

select test.own('leo', 'OWN001', 'OWN002', 'OWN003', 'OWN004', 'OWN005');
select test.eq('6 room', '5 own + 2 group: one gets in', test.eff('leo'),
  'GRP001:GRP009 OWN001 OWN002 OWN003 OWN004 OWN005');
select test.eq('6 room', '5+1: the other is full', test.why('marta', 'leo', 'GRP002'), 'full');
select test.eq('6 room', '5+1: my_no_room', test.gg('leo') ->> 'my_no_room', '["GRP002"]');

select test.own('leo', 'OWN001', 'OWN002', 'OWN003', 'OWN004', 'OWN005', 'OWN006');
select test.eq('6 room', '6+1: own untouched', test.eff('leo'),
  'OWN001 OWN002 OWN003 OWN004 OWN005 OWN006');
select test.eq('6 room', '6+1: my_no_room', test.gg('leo') ->> 'my_no_room', '["GRP001", "GRP002"]');
select test.eq('6 room', '6+1: queue not rewritten', test.queue('leo'),
  'OWN001 OWN002 OWN003 OWN004 OWN005 OWN006');

select test.own('leo', 'OWN001', 'OWN002', 'OWN003', 'OWN004', 'OWN005');
select test.eq('6 room', 'room freed: first group hour enters alone', test.eff('leo'),
  'GRP001:GRP009 OWN001 OWN002 OWN003 OWN004 OWN005');
select test.own('leo', 'OWN001', 'OWN002', 'OWN003', 'OWN004');
select test.eq('6 room', 'two free: both, in group order', test.eff('leo'),
  'GRP001:GRP009 GRP002 OWN001 OWN002 OWN003 OWN004');

-- A shared hour takes no extra room, wherever it sits.
select test.own('leo', 'OWN001', 'OWN002', 'OWN003', 'OWN004', 'OWN005', 'GRP002');
select test.eq('6 room', 'shared hour still fits with 6 own', test.eff('leo'),
  'GRP002 OWN001 OWN002 OWN003 OWN004 OWN005');
select test.eq('6 room', 'never more than 6 (all users)',
  (select max(jsonb_array_length(public.current_bookings(id)))::text from auth.users), '6');

update public.app_settings set settings = '{"limits": {"max_per_activity": 2}}';
select test.own('nico', 'OWN001');
select test.eq('6 room', 'limit comes from app_settings', test.eff('nico'), 'GRP001:GRP009 OWN001');
update public.app_settings set settings = '{}';
delete from public.booking_queue where user_id = test.u('nico');

-- @commit
-- ============================================================
-- Shared hour: once, group plan B wins, own as fallback.
-- ============================================================

select test.own('leo', 'OWN001', 'GRP002:OWN007', 'GRP001:OWN008');
select test.eq('7 shared hour', 'counted once, group plan B wins, own if none', test.eff('leo'),
  'GRP001:GRP009 GRP002:OWN007 OWN001');
select test.eq('7 shared hour', 'my_hours flags',
  (select string_agg(concat_ws(' ', e ->> 'group_code', e ->> 'from_group', e ->> 'own'), ', ')
   from jsonb_array_elements(test.gg('leo') -> 'my_hours') e),
  'GRP001 true true, GRP002 true true, OWN001 false true');

select test.own('leo', 'OWN001:GRP001,OWN009', 'GRP009');
select test.eq('7 shared hour', 'no preferred code among alternatives', test.eff('leo'),
  'GRP001 GRP002 OWN001:OWN009 GRP009');

select test.eq('contract', 'member cannot set hours',
  test.set_hours('leo', 'GRP005'), 'ERR not_group_leader');

select test.eq('8 group list', label,
  test.call('marta', format('select public.set_group_bookings(%L::jsonb)', p)), 'ERR ' || code)
from (values
  ('not an array', '{}', 'invalid_bookings'),
  ('7 hours', test.j('AAA001','AAA002','AAA003','AAA004','AAA005','AAA006','AAA007')::text, 'too_many_bookings'),
  ('two plan B', test.j('AAA001:AAA002,AAA003')::text, 'too_many_alternatives'),
  ('duplicate', test.j('AAA001','AAA001')::text, 'duplicate_group_code'),
  ('bad code', test.j('aaa001')::text, 'invalid_group_code'),
  ('bad plan B', test.j('AAA001:x')::text, 'invalid_group_code'),
  ('number as code', '[{"group_code": 1}]', 'invalid_group_code'),
  ('not an object', '["AAA001"]', 'invalid_group_code'),
  ('plan B not an array', '[{"group_code": "AAA001", "alternatives": "AAA002"}]', 'invalid_bookings'),
  ('null plan B entry', '[{"group_code": "AAA001", "alternatives": [null]}]', 'invalid_group_code'),
  ('too large', '[{"group_code": "AAA001", "x": "' || (select string_agg(md5(i::text), '') from generate_series(1, 2000) i) || '"}]', 'bookings_too_large')
) t(label, p, code);
select test.eq('8 group list', 'SQL null', test.call('marta', 'select public.set_group_bookings(null)'), 'ERR invalid_bookings');

select test.set_hours('marta', 'AAA001','AAA002','AAA003','AAA004','AAA005','AAA006');
select test.eq('8 group list', '6 hours allowed',
  jsonb_array_length(test.gg('marta') #> '{group,hours}')::text, '6');
delete from public.booking_queue where user_id = test.u('leo');
select test.eq('8 group list', '6 group hours booked in order', test.eff('leo'),
  'AAA001 AAA002 AAA003 AAA004 AAA005 AAA006');

select test.set_hours('marta', 'GRP001:GRP002', 'GRP002');
select test.eq('8 group list', 'plan B equal to a group hour is dropped',
  test.gg('marta') #>> '{group,hours,0,alternatives}', '[]');

-- @commit
-- ============================================================
-- Saying no.
-- ============================================================

select test.set_hours('marta', 'GRP001:GRP009', 'GRP002');
select test.own('leo', 'OWN001', 'GRP002:OWN007');
select test.eq('5 no means out', 'opt out of a shared hour', test.hour_of('leo', 'GRP002', false), '');
select test.eq('5 no means out', 'removed from own queue', test.queue('leo'), 'OWN001');
select test.eq('4 sticky no', 'not booked', test.eff('leo'), 'GRP001:GRP009 OWN001');
select test.eq('4 sticky no', 'leader sees opted_out', test.why('marta', 'leo', 'GRP002'), 'opted_out');
select test.eq('4 sticky no', 'unknown hour', test.hour_of('leo', 'ZZZ999', false), 'ERR hour_not_in_group');

-- @commit
select test.set_hours('marta', 'GRP001:GRP009');
select test.set_hours('marta', 'GRP001:GRP009', 'GRP002');
select test.eq('4 sticky no', 'removed and put back: still out', test.eff('leo'), 'GRP001:GRP009 OWN001');
select test.set_hours('marta', 'GRP001:GRP002');
select test.eq('4 sticky no', 'group plan B never lands on a refused hour', test.eff('leo'), 'GRP001 OWN001');
select test.eq('4 sticky no', 'others still get that plan B', test.eff('sara'), 'GRP001:GRP002');
select test.set_hours('marta', 'GRP001:GRP009', 'GRP002');
select test.eq('4 sticky no', 'join again', test.hour_of('leo', 'GRP002', true), '');
select test.eq('4 sticky no', 'booked again', test.eff('leo'), 'GRP001:GRP009 GRP002 OWN001');
select test.eq('4 sticky no', 'leader can opt out too', test.hour_of('marta', 'GRP001', false), '');
select test.eq('4 sticky no', 'leader out', test.eff('marta'), 'GRP002');
select test.hour_of('marta', 'GRP001', true);

-- Forgotten on leaving.
select test.hour_of('nico', 'GRP001', false);
select test.eq('4 sticky no', 'leave', test.call('nico', 'select public.leave_group()'), '');

-- @commit
select test.eq('notice', 'leaving on purpose: no notice', test.notice('nico'), 'none');
select test.eq('4 sticky no', 'left: opt-outs gone',
  (select count(*)::text from public.group_opt_outs where user_id = test.u('nico')), '0');
select test.invite('marta', 'nico');
select test.accept('marta', 'nico');
select test.eq('4 sticky no', 'back in the group: hour booked', test.eff('nico'), 'GRP001:GRP009 GRP002');

-- @commit
-- ============================================================
-- Reasons and privacy. sara: full. nico: opted out. ivan: rejected password.
-- leo: no credentials.
-- ============================================================

select test.own('sara', 'OWN001', 'OWN002', 'OWN003', 'OWN004', 'OWN005', 'OWN006');
select test.hour_of('nico', 'GRP001', false);
update public.upv_credentials set rejected_at = now() where user_id = test.u('ivan');
select test.run('service_role', null, format(
  'select public.mark_credentials_rejected(%L, ''s-ivan'')::text', test.u('ivan')));
delete from public.upv_credentials where user_id = test.u('leo');

-- @commit
select test.eq('reasons', 'leader: ' || who, test.why('marta', who, 'GRP001'), want)
from (values ('sara','full'), ('nico','opted_out'), ('ivan','cannot_book'), ('leo','cannot_book'), ('marta','going')) t(who, want);
select test.eq('reasons', 'member sees other ' || who || ' without reason', test.why('nico', who, 'GRP001'), 'hidden')
from unnest(array['sara','ivan','leo']) who;
select test.eq('reasons', 'own reason: full', test.why('sara', 'sara', 'GRP001'), 'full');
select test.eq('reasons', 'own reason: opted_out', test.why('nico', 'nico', 'GRP001'), 'opted_out');
select test.eq('reasons', 'own reason: rejected password', test.why('ivan', 'ivan', 'GRP001'), 'credentials_rejected');
select test.eq('reasons', 'own reason: no credentials', test.why('leo', 'leo', 'GRP001'), 'no_credentials');
select test.eq('reasons', 'no password detail anywhere for the leader',
  (test.gg('marta')::text ~ 'credentials')::text, 'false');
select test.eq('reasons', 'no foreign reason anywhere for a member',
  (test.gg('nico')::text ~ '"(full|cannot_book|credentials_rejected|no_credentials)"')::text, 'false');
select test.eq('reasons', 'cannot_book before full', test.why('marta', 'leo', 'GRP002'), 'cannot_book');
select test.hour_of('sara', 'GRP001', false);
select test.eq('reasons', 'opted_out before full', test.why('marta', 'sara', 'GRP001'), 'opted_out');
select test.hour_of('sara', 'GRP001', true);

select test.eq('privacy', 'get_group never carries a user id (' || n || ')',
  (select count(*)::text from auth.users u where position(u.id::text in test.gg(n)::text) > 0), '0')
from unnest(array['marta','nico','zoe']) n;
select test.eq('privacy', 'member gets no invitations/friends lists',
  concat_ws(',', jsonb_typeof(test.gg('nico') #> '{group,invitations}'), jsonb_typeof(test.gg('nico') #> '{group,friends}')),
  'null,null');
select test.eq('privacy', 'member sees no other hours',
  (test.gg('nico')::text ~ 'OWN00')::text, 'false');
select test.eq('privacy', 'stranger sees nothing',
  test.gg('zoe')::text,
  '{"group": null, "notice": null, "my_hours": [], "my_no_room": [], "invitations": []}');
select test.eq('contract', 'leader friend statuses',
  (select string_agg((f ->> 'alias') || '=' || (f ->> 'status'), ',' order by f ->> 'alias')
   from jsonb_array_elements(test.gg('marta') #> '{group,friends}') f),
  'ivan=member,leo=member,nico=member,pau=in_other_group,sara=member');
select test.eq('contract', 'current_bookings of nobody', public.current_bookings(test.u('zoe'))::text, '[]');
select test.eq('contract', 'batch_roster keeps the rejected flag',
  (select credentials_rejected::text from public.batch_roster() where email = 'ivan@x.test'), 'true');
select test.eq('contract', 'batch_roster skips who has no credentials',
  (select count(*)::text from public.batch_roster() where email = 'leo@x.test'), '0');

-- @commit
-- ============================================================
-- Who can do what, calling everything directly.
-- ============================================================

insert into public.group_invitations (group_id, user_id, friendship_id)
  select g.id, test.u('zoe'), test.befriend('marta', 'zoe')
  from public.groups g where g.leader_id = test.u('marta');
select test.mk('eve');
create table test.calls (fn text, sql text);
insert into test.calls values
  ('create_group', 'select public.create_group(''x'')'),
  ('delete_group', 'select public.delete_group()'),
  ('invite_to_group', format('select public.invite_to_group(%L)', test.fid('marta', 'leo'))),
  ('cancel_group_invitation', format('select public.cancel_group_invitation(%L)', test.inv('marta', 'zoe'))),
  ('respond_group_invitation', format('select public.respond_group_invitation(%L, true)', test.inv('marta', 'zoe'))),
  ('leave_group', 'select public.leave_group()'),
  ('remove_group_member', format('select public.remove_group_member(%L)', test.mid('sara'))),
  ('set_group_bookings', 'select public.set_group_bookings(''[]'')'),
  ('set_group_hour', 'select public.set_group_hour(''GRP001'', false)'),
  ('dismiss_group_notice', 'select public.dismiss_group_notice()'),
  ('get_group', 'select public.get_group()'),
  ('list_friends', 'select count(*) from public.list_friends()'),
  ('batch_roster', 'select count(*) from public.batch_roster()'),
  ('current_bookings', format('select public.current_bookings(%L)', test.u('leo'))),
  ('effective_hours', format('select count(*) from public.effective_hours(%L)', test.u('leo'))),
  ('group_max_hours', 'select public.group_max_hours()'),
  ('group_signal', format('select public.group_signal(array[%L]::uuid[], true, ''pwn'')', test.u('leo'))),
  ('group_peers', format('select public.group_peers(%L)', test.u('leo'))),
  ('group_audience', format('select public.group_audience(%L)', test.u('leo'))),
  ('group_friend_leaders', format('select public.group_friend_leaders(%L)', test.u('leo'))),
  ('group_begin', 'select public.group_begin()'),
  ('group_lock_users', format('select public.group_lock_users(array[%L]::uuid[])', test.u('leo'))),
  ('group_led_by', format('select public.group_led_by(%L)', test.u('marta')));

select test.eq('access', 'anon calls ' || fn,
  regexp_replace(test.run('anon', null, sql), 'permission denied for function \w+', 'denied'), 'ERR denied')
from test.calls;
select test.eq('access', 'signed in calls internal ' || fn,
  regexp_replace(test.call('marta', sql), 'permission denied for function \w+', 'denied'), 'ERR denied')
from test.calls where fn in ('batch_roster','current_bookings','effective_hours','group_max_hours',
  'group_signal','group_peers','group_audience','group_friend_leaders','group_begin',
  'group_lock_users','group_led_by');

-- eve, outside: her own friendship list is empty, ids are not hers.
select test.eq('access', 'outsider ' || fn, test.call('eve', sql), want)
from test.calls join (values
  ('delete_group', 'ERR not_in_group'),
  ('invite_to_group', 'ERR not_in_group'),
  ('cancel_group_invitation', 'ERR not_in_group'),
  ('respond_group_invitation', 'ERR invitation_not_found'),
  ('leave_group', 'ERR not_in_group'),
  ('remove_group_member', 'ERR not_in_group'),
  ('set_group_bookings', 'ERR not_in_group'),
  ('set_group_hour', 'ERR not_in_group'),
  ('dismiss_group_notice', '')
) w(f, want) on w.f = fn;

-- nico, a member who does not lead.
select test.eq('access', 'member ' || fn, test.call('nico', sql), want)
from test.calls join (values
  ('create_group', 'ERR already_in_group'),
  ('delete_group', 'ERR not_group_leader'),
  ('invite_to_group', 'ERR not_group_leader'),
  ('cancel_group_invitation', 'ERR not_group_leader'),
  ('respond_group_invitation', 'ERR invitation_not_found'),
  ('remove_group_member', 'ERR not_group_leader'),
  ('set_group_bookings', 'ERR not_group_leader')
) w(f, want) on w.f = fn;

-- Another leader cannot touch this group's ids.
select test.eq('access', 'other leader ' || fn, test.call('pau', sql), want)
from test.calls join (values
  ('cancel_group_invitation', 'ERR invitation_not_found'),
  ('remove_group_member', 'ERR member_not_found')
) w(f, want) on w.f = fn;
select test.eq('access', 'leader cannot remove self',
  test.call('marta', format('select public.remove_group_member(%L)', test.mid('marta'))),
  'ERR cannot_remove_self');
select test.eq('access', 'signed out: ' || fn, test.run('authenticated', null, sql), 'ERR not_signed_in')
from test.calls where fn in ('create_group','delete_group','invite_to_group','cancel_group_invitation',
  'respond_group_invitation','leave_group','remove_group_member','set_group_bookings','set_group_hour',
  'dismiss_group_notice','get_group');

select test.eq('access', r || ' ' || op || ' ' || t,
  regexp_replace(test.run(r, case when r = 'authenticated' then test.u(who) end, stmt),
                 'permission denied for table \w+', 'denied'), 'ERR denied')
from unnest(array['anon','authenticated']) r
cross join unnest(array['leo','marta']) who
cross join unnest(array['groups','group_members','group_opt_outs','group_invitations',
                        'group_invitation_log','group_signals']) t
cross join lateral (values
  ('select', format('select count(*) from public.%I', t)),
  ('insert', format('with x as (insert into public.%I default values returning 1) select count(*) from x', t)),
  ('update', format('with x as (update public.%I set %I = %I returning 1) select count(*) from x', t,
     (select column_name from information_schema.columns where table_schema = 'public' and table_name = t order by ordinal_position limit 1),
     (select column_name from information_schema.columns where table_schema = 'public' and table_name = t order by ordinal_position limit 1))),
  ('delete', format('with x as (delete from public.%I returning 1) select count(*) from x', t))
) s(op, stmt)
where not (r = 'authenticated' and t = 'group_signals' and op = 'select')
  and (r = 'authenticated' or who = 'leo');

select test.eq('access', 'group_signals: only own row',
  test.call('leo', 'select string_agg(user_id::text, '','') from public.group_signals'), test.u('leo')::text);
select test.eq('access', 'group_signals is in supabase_realtime',
  (select count(*)::text from pg_publication_tables where pubname = 'supabase_realtime' and tablename like 'group%'), '1');
select test.eq('access', 'no function in public is open to anon (but 0001 trigger helpers)',
  (select coalesce(string_agg(proname, ',' order by proname), '') from pg_proc
   where pronamespace = 'public'::regnamespace and prosecdef
     and has_function_privilege('anon', oid, 'execute') and prorettype <> 'trigger'::regtype), '');
select test.eq('access', 'every definer function pins search_path',
  (select count(*)::text from pg_proc where pronamespace = 'public'::regnamespace and prosecdef
     and coalesce(array_to_string(proconfig, ','), '') !~ 'search_path=public'), '0');

-- @commit
-- ============================================================
-- Removal, cancelling, deleting the group: notices.
-- ============================================================

select test.eq('contract', 'leader cancels an invitation',
  test.call('marta', format('select public.cancel_group_invitation(%L)', test.inv('marta', 'zoe'))), '');
select test.eq('contract', 'leader removes sara',
  test.call('marta', format('select public.remove_group_member(%L)', test.mid('sara'))), '');

-- @commit
select test.eq('notice', 'removed: notice', test.notice('sara'), 'Tarde');
select test.eq('6 room', 'removed: own hours stay', test.eff('sara'),
  'OWN001 OWN002 OWN003 OWN004 OWN005 OWN006');
select test.eq('notice', 'dismiss', test.call('sara', 'select public.dismiss_group_notice()'), '');
select test.eq('notice', 'dismissed', test.notice('sara'), 'none');
select test.eq('1 one group', 'leader deletes the group', test.call('marta', 'select public.delete_group()'), '');

-- @commit
select test.eq('1 one group', 'gone for everyone',
  (select count(*)::text from public.group_members where group_name = 'Tarde'), '0');
select test.eq('notice', 'group deleted: ' || n, test.notice(n), 'Tarde')
from unnest(array['leo','nico','ivan']) n;
select test.eq('notice', 'the leader who deletes it: none', test.notice('marta'), 'none');
select test.eq('6 room', 'group gone: own queue only', test.eff('leo'), 'OWN001');
select test.eq('notice', 'creating a group clears it', test.call('leo', 'select public.create_group(''Leo'')'), '');

-- @commit
select test.eq('notice', 'cleared on create', test.notice('leo'), 'none');
select test.invite('leo', 'nico');
select test.accept('leo', 'nico');

-- @commit
select test.eq('notice', 'cleared on join', test.notice('nico'), 'none');

-- @commit
-- ============================================================
-- Invitations: brakes, one group on joining.
-- ============================================================

select test.mk('lea'), test.mk('gus'), test.mk('bo');
select test.befriend(a, b) from (values ('lea','gus'), ('bo','gus'), ('lea','bo')) t(a, b);
select test.call('lea', 'select public.create_group(''Lea'')'), test.call('bo', 'select public.create_group(''Bo'')');
select test.invite('lea', 'gus'), test.invite('bo', 'gus');
select test.accept('lea', 'gus');
select test.eq('1 one group', 'joining drops the other invitations',
  (select count(*)::text from public.group_invitations where user_id = test.u('gus')), '0');
select test.call('gus', 'select public.leave_group()');

select test.invite('lea', 'gus');
select test.eq('abuse', 'decline', test.accept('lea', 'gus', false), '');
select test.eq('abuse', 'reinvite after decline', test.invite('lea', 'gus'), 'ERR invite_cooldown');
update public.group_invitation_log set declined_at = now() - interval '25 hours' where declined_at is not null;
select test.eq('abuse', '24 h later', test.invite('lea', 'gus'), '');

-- Unfriending kills a pending invitation.
insert into test.memo values ('old_inv', test.inv('lea', 'gus')::text);
delete from public.friendships where id = test.fid('lea', 'gus');
select test.eq('2 friends only', 'accept after unfriending',
  test.call('gus', format('select public.respond_group_invitation(%L, true)', (select v from test.memo where k = 'old_inv'))),
  'ERR invitation_not_found');
select test.befriend('lea', 'gus');

delete from public.group_invitation_log;
insert into public.group_invitation_log (leader_id, invitee_id)
  select test.u('lea'), test.u('bo') from generate_series(1, 19);
select test.eq('abuse', '20th invitation this hour', test.invite('lea', 'gus'), '');
select test.call('lea', format('select public.cancel_group_invitation(%L)', test.inv('lea', 'gus')));
select test.eq('abuse', '21st', test.invite('lea', 'gus'), 'ERR invite_rate_limited');
select test.call('lea', 'select public.delete_group()'), test.call('lea', 'select public.create_group(''Lea2'')');
select test.eq('abuse', 'a new group does not reset the count', test.invite('lea', 'gus'), 'ERR invite_rate_limited');
delete from public.group_invitation_log;

-- Cap: 10 between members and pending. lea + 8 pending = 9.
select test.mk('c' || i) from generate_series(1, 10) i;
select test.befriend('lea', 'c' || i) from generate_series(1, 10) i;
select test.invite('lea', 'c' || i) from generate_series(1, 8) i;
select test.accept('lea', 'c' || i) from generate_series(1, 4) i;
select test.eq('abuse', 'tenth place', test.invite('lea', 'c9'), '');
select test.eq('abuse', 'eleventh', test.invite('lea', 'c10'), 'ERR group_full');
select test.eq('abuse', 'already a member', test.invite('lea', 'c1'), 'ERR already_member');

-- @commit
-- ============================================================
-- Signals: who hears about what.
-- ============================================================

select test.mk(n) from unnest(array['lid','mem','invd','amigo','fuera']) n;
select test.befriend('lid', n) from unnest(array['mem','invd','amigo']) n;
select test.call('lid', 'select public.create_group(''Sig'')');
select test.invite('lid', 'mem');
select test.accept('lid', 'mem');
select test.invite('lid', 'invd');
create table test.seen (name text, at timestamptz);
create function test.snap() returns void language sql as $$
  delete from test.seen;
  insert into test.seen select n, (select changed_at from public.group_signals where user_id = test.u(n))
  from unnest(array['lid','mem','invd','amigo','fuera']) n;
$$;
create function test.signalled() returns text language sql as $$
  select coalesce(string_agg(s.name, ',' order by s.name), '')
  from test.seen s join public.group_signals g on g.user_id = test.u(s.name)
  where g.changed_at is distinct from s.at;
$$;

-- @commit
select test.snap();
-- @commit
select test.set_hours('lid', 'SIG001');
-- @commit
select test.eq('realtime', 'hours change', test.signalled(), 'invd,lid,mem');
select test.snap();
-- @commit
select test.hour_of('mem', 'SIG001', false);
-- @commit
select test.eq('realtime', 'opt out', test.signalled(), 'lid,mem');
select test.snap();
-- @commit
-- The member saves their queue exactly as the web does today (REST).
select test.eq('compat', 'member writes booking_queue directly',
  test.call('mem', format('with x as (insert into public.booking_queue (user_id, bookings) values (%L, %L) returning 1) select count(*) from x',
    test.u('mem'), test.j('OWN001'))), '1');
-- @commit
select test.eq('realtime', 'member queue', test.signalled(), 'lid,mem');
select test.snap();
-- @commit
select test.run('service_role', null, format('select public.mark_credentials_rejected(%L, ''s-mem'')::text', test.u('mem')));
-- @commit
select test.eq('realtime', 'member password rejected', test.signalled(), 'lid,mem');
select test.snap();
-- @commit
update public.profiles set alias = 'mem2' where user_id = test.u('mem');
-- @commit
select test.eq('realtime', 'member alias', test.signalled(), 'lid,mem');
select test.snap();
-- @commit
update public.profiles set alias = 'amigo2' where user_id = test.u('amigo');
-- @commit
select test.eq('realtime', 'friend alias (leader friends list)', test.signalled(), 'lid');
select test.snap();
-- @commit
delete from public.friendships where id = test.fid('lid', 'amigo');
-- @commit
select test.eq('realtime', 'unfriend (leader friends list)', test.signalled(), 'lid');
select test.snap();
-- @commit
select test.own('fuera', 'OWN001');
-- @commit
select test.eq('realtime', 'outsider queue: nobody', test.signalled(), '');
select test.snap();
-- @commit
select test.accept('lid', 'invd', false);
-- @commit
select test.eq('realtime', 'invitation declined', test.signalled(), 'invd,lid');
select test.snap();

-- @commit
-- ============================================================
-- Deleting accounts (as the auth service, which has no rights on public).
-- ============================================================

select test.mk(n) from unnest(array['dl','dm','di','dx']) n;
select test.befriend('dl', n) from unnest(array['dm','di','dx']) n;
select test.call('dl', 'select public.create_group(''Borrar'')');
select test.invite('dl', 'dm'), test.invite('dl', 'dx');
select test.accept('dl', 'dm'), test.accept('dl', 'dx');
select test.invite('dl', 'di');
select test.set_hours('dl', 'DEL001');
select test.own('dm', 'OWN001'), test.own('dl', 'OWN001'), test.own('di', 'OWN001');
select test.hour_of('dm', 'DEL001', false);

-- @commit
select test.eq('deletion', 'invitee account', test.delete_account('di'), '1');
-- @commit
select test.eq('deletion', 'invitation gone',
  jsonb_array_length(test.gg('dl') #> '{group,invitations}')::text, '0');
select test.eq('deletion', 'member account', test.delete_account('dm'), '1');
-- @commit
select test.eq('deletion', 'member gone, opt-outs too',
  concat_ws(',', jsonb_array_length(test.gg('dl') #> '{group,members}'),
    (select count(*) from public.group_opt_outs where user_id = test.u('dm'))), '2,0');
select test.eq('deletion', 'leader account', test.delete_account('dl'), '1');
-- @commit
select test.eq('deletion', 'group gone with the leader',
  (select count(*)::text from public.group_members where group_name = 'Borrar'), '0');
select test.eq('notice', 'leader deleted their account: notice', test.notice('dx'), 'Borrar');
select test.eq('deletion', 'member left with own hours', test.eff('dx'), '');
select test.eq('deletion', 'no rows left for deleted users',
  (select count(*)::text from public.group_signals s where s.user_id in (test.u('dl'), test.u('dm'), test.u('di'))), '0');
