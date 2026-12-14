-- Just enough of Supabase for the migrations to run on a throwaway Postgres:
-- the API roles, a non-superuser owner standing in for `postgres`, the auth
-- schema, the default privileges and the Realtime publication.
-- Run once, as a superuser, on an empty database. NEVER on a real project.

-- Roles belong to the whole cluster, not to one database.
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'anon') then
    create role anon nologin;
    create role authenticated nologin;
    create role service_role nologin bypassrls;
    create role supabase_auth_admin nologin;
    create role sb_postgres login password 'sb' bypassrls;
  end if;
end;
$$;

create schema auth authorization supabase_auth_admin;

create table auth.users (
  id uuid primary key default gen_random_uuid(),
  email text,
  phone text unique
);
alter table auth.users owner to supabase_auth_admin;

create function auth.uid() returns uuid language sql stable
as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;

create function auth.role() returns text language sql stable
as $$ select nullif(current_setting('request.jwt.claim.role', true), '') $$;

grant usage on schema auth to anon, authenticated, service_role, sb_postgres;
grant all on auth.users to sb_postgres;

alter schema public owner to sb_postgres;
grant usage on schema public to anon, authenticated, service_role, supabase_auth_admin;

alter default privileges for role sb_postgres in schema public
  grant all on tables to anon, authenticated, service_role;
alter default privileges for role sb_postgres in schema public
  grant all on sequences to anon, authenticated, service_role;
alter default privileges for role sb_postgres in schema public
  grant all on functions to anon, authenticated, service_role;

do $$
begin
  execute format('grant create on database %I to sb_postgres', current_database());
end;
$$;

create publication supabase_realtime;
alter publication supabase_realtime owner to sb_postgres;
