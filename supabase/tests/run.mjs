// Runs every check for 0012_groups.sql on a throwaway embedded Postgres.
//
//   npm install embedded-postgres@17.12.0-beta.19 pg   (in any scratch folder)
//   node supabase/tests/run.mjs --deps <that folder> [--migration <file>]
//
// --migration swaps 0012 for another file (to check the checks). The data
// directory lives inside --deps and is removed at the end.

import { createRequire } from "node:module";
import { readFileSync, readdirSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const args = {};
for (let k = 2; k < process.argv.length; k += 2) args[process.argv[k].slice(2)] = process.argv[k + 1];
if (!args.deps) throw new Error("--deps <folder with node_modules> is required");

const here = dirname(fileURLToPath(import.meta.url));
const migrations = join(here, "..", "migrations");
const deps = resolve(args.deps);
const require = createRequire(join(deps, "package.json"));
const EmbeddedPostgres = (await import(pathToFileURL(require.resolve("embedded-postgres")))).default;
const { Client } = require("pg");

const read = (p) => readFileSync(p, "utf8");
const files = readdirSync(migrations).filter((f) => f.endsWith(".sql")).sort();
const before = files.filter((f) => f < "0012").map((f) => join(migrations, f));
const target = args.migration ? resolve(args.migration) : join(migrations, "0012_groups.sql");

const port = 55000 + (process.pid % 5000);
const dataDir = join(deps, `pgdata-${process.pid}`);
const server = new EmbeddedPostgres({
  databaseDir: dataDir,
  user: "postgres",
  password: "pg",
  port,
  persistent: false,
  initdbFlags: ["--encoding=UTF8", "--locale=C"],
  onLog: () => {},
  onError: () => {},
});

const clients = [];
async function connect(database, user = "postgres", password = "pg") {
  const c = new Client({ host: "127.0.0.1", port, database, user, password });
  await c.connect();
  clients.push(c);
  return c;
}

async function freshDatabase(name, migrationFiles) {
  await server.createDatabase(name);
  const admin = await connect(name);
  await admin.query(read(join(here, "prologue.sql")));
  const owner = await connect(name, "sb_postgres", "sb");
  for (const f of migrationFiles) await owner.query(read(f));
  return { admin, owner };
}

const results = [];
const check = (area, name, ok, detail = "") => results.push({ area, name, ok: !!ok, detail });
const eq = (area, name, got, want) =>
  check(area, name, JSON.stringify(got) === JSON.stringify(want), `got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`);

const uid = (name) => `md5('${name}')::uuid`;
async function signIn(client, name) {
  await client.query(
    `select set_config('request.jwt.claim.sub', md5('${name}')::uuid::text, false),
            set_config('request.jwt.claim.role', 'authenticated', false)`,
  );
  await client.query("set role authenticated");
}
const attempt = (client, sql) => client.query(sql).then(() => "ok", (e) => e.message);
const one = async (client, sql) => Object.values((await client.query(sql)).rows[0] ?? {})[0];

// ---------------------------------------------------------------- compat
async function compat() {
  const { admin, owner } = await freshDatabase("compat", before);
  const names = ["ana", "beto", "caro", "dani", "eli", "fede"];
  for (const n of names) {
    await admin.query(`insert into auth.users (id, email) values (${uid(n)}, '${n}@x.test');
      update public.profiles set alias = '${n}' where user_id = ${uid(n)}`);
  }
  for (const n of ["ana", "beto", "caro", "eli", "fede"]) {
    await admin.query(`insert into public.upv_credentials (user_id, sealed, key_id) values (${uid(n)}, 's-${n}', 'k')`);
  }
  await admin.query("update public.upv_credentials set rejected_at = now() where user_id = md5('caro')::uuid");
  await admin.query(`select set_config('request.jwt.claim.role', 'service_role', false)`);
  await admin.query(`select public.mark_credentials_rejected(${uid("caro")}, 's-caro')`);
  const queues = {
    // Plan B equal to a preferred code, repeated plan B, and no key at all:
    ana: '[{"group_code":"AAA001","alternatives":["AAA002","AAA002"]},{"group_code":"AAA002"}]',
    beto: "[]",
    caro: '[{"group_code":"CCC001","alternatives":[],"extra":1}]',
    dani: '[{"group_code":"DDD001","alternatives":[]}]',
    fede: '[{"group_code":"FFF001","alternatives":["AAA001"]}]',
  };
  for (const [n, q] of Object.entries(queues)) {
    await admin.query(`insert into public.booking_queue (user_id, bookings) values (${uid(n)}, '${q}')`);
  }
  await admin.query(`insert into public.friendships (requester_id, addressee_id, status) values
    (${uid("ana")}, ${uid("beto")}, 'accepted'), (${uid("ana")}, ${uid("caro")}, 'accepted'),
    (${uid("eli")}, ${uid("ana")}, 'accepted'), (${uid("ana")}, ${uid("dani")}, 'pending')`);

  const snapshot = async () => {
    const roster = (await admin.query("select * from public.batch_roster() order by email")).rows;
    const friends = {};
    for (const n of names) {
      const c = await connect("compat");
      await signIn(c, n);
      friends[n] = (await c.query("select * from public.list_friends()")).rows;
    }
    return { roster, friends };
  };
  const was = await snapshot();
  await owner.query(read(target));
  const is = await snapshot();
  eq("compat", `batch_roster identical (${was.roster.length} rows)`, is.roster, was.roster);
  eq("compat", `list_friends identical (${names.length} users)`, is.friends, was.friends);

  const web = await connect("compat");
  await signIn(web, "beto");
  eq("compat", "queue upsert over REST still works", await attempt(web,
    `insert into public.booking_queue (user_id, bookings) values (${uid("beto")}, '[{"group_code":"BBB001"}]')
     on conflict (user_id) do update set bookings = excluded.bookings`), "ok");
  eq("compat", "credentials upsert still works", await attempt(web,
    `insert into public.upv_credentials (user_id, sealed, key_id) values (${uid("beto")}, 's2', 'k')
     on conflict (user_id) do update set sealed = excluded.sealed`), "ok");
}

// ---------------------------------------------------------------- atomic
async function atomic() {
  const { admin, owner } = await freshDatabase("atomic", before);
  const broken = read(target).replace(/notify pgrst, 'reload schema';\s*commit;/, "select 1/0;\ncommit;");
  const failed = await attempt(owner, broken);
  await owner.query("rollback");
  eq("atomic", "a failure at the end fails", failed, "division by zero");
  eq("atomic", "and leaves nothing behind",
    await one(admin, `select (select count(*) from pg_class where relname like 'group%' and relnamespace = 'public'::regnamespace)
      + (select count(*) from pg_proc where proname like '%group%' and pronamespace = 'public'::regnamespace) as n`), "0");
}

// ---------------------------------------------------------------- rules
async function rules() {
  const { admin } = await freshDatabase("rules", [...before, target]);
  for (const chunk of read(join(here, "0012_groups.sql")).split(/^-- @commit.*$/m)) {
    await admin.query(chunk);
  }
  const rows = (await admin.query("select area, name, ok, detail from test.results order by n")).rows;
  results.push(...rows);
}

// ------------------------------------------------------------ concurrency
async function concurrency() {
  const { admin } = await freshDatabase("race", [...before, target]);
  const reset = () => admin.query("delete from auth.users");
  const mk = async (...names) => {
    for (const n of names) {
      await admin.query(`insert into auth.users (id, email) values (${uid(n)}, '${n}@x.test');
        insert into public.upv_credentials (user_id, sealed, key_id) values (${uid(n)}, 's', 'k')`);
    }
  };
  const befriend = (a, b) => admin.query(
    `insert into public.friendships (requester_id, addressee_id, status) values (${uid(a)}, ${uid(b)}, 'accepted')`);
  const fid = (a, b) => one(admin, `select id from public.friendships where
    (requester_id = ${uid(a)} and addressee_id = ${uid(b)}) or (requester_id = ${uid(b)} and addressee_id = ${uid(a)})`);
  const session = async (name) => {
    const c = await connect("race");
    await signIn(c, name);
    return c;
  };
  const authAdmin = async () => {
    const c = await connect("race");
    await c.query("set role supabase_auth_admin");
    return c;
  };
  const invite = async (leader, name) =>
    attempt(leader.c, `select public.invite_to_group('${await fid(leader.n, name)}')`);
  const invId = (leader, name) => one(admin, `select i.id from public.group_invitations i
    join public.groups g on g.id = i.group_id where g.leader_id = ${uid(leader)} and i.user_id = ${uid(name)}`);
  const memberships = (name) => one(admin, `select count(*)::int from public.group_members where user_id = ${uid(name)}`);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const ROUNDS = 25;

  // Two invitations, accepted at once.
  let bad = 0;
  for (let i = 0; i < ROUNDS; i++) {
    await reset();
    await mk("a", "b", "c");
    await befriend("a", "c");
    await befriend("b", "c");
    const [a, b, c1, c2] = [await session("a"), await session("b"), await session("c"), await session("c")];
    await a.query("select public.create_group('A')");
    await b.query("select public.create_group('B')");
    await invite({ c: a, n: "a" }, "c");
    await invite({ c: b, n: "b" }, "c");
    const ids = [await invId("a", "c"), await invId("b", "c")];
    const out = await Promise.all([c1, c2].map((c, k) =>
      attempt(c, `select public.respond_group_invitation('${ids[k]}', true)`)));
    if (out.filter((r) => r === "ok").length !== 1 || (await memberships("c")) !== 1
      || !out.includes("invitation_not_found")) bad++;
    for (const c of [a, b, c1, c2]) await c.end();
  }
  eq("concurrency", `accept two invitations at once, one wins (${ROUNDS} rounds)`, bad, 0);

  // Create and accept at once.
  bad = 0;
  const winners = new Set();
  for (let i = 0; i < ROUNDS; i++) {
    await reset();
    await mk("a", "c");
    await befriend("a", "c");
    const [a, c1, c2] = [await session("a"), await session("c"), await session("c")];
    await a.query("select public.create_group('A')");
    await invite({ c: a, n: "a" }, "c");
    const id = await invId("a", "c");
    const jobs = [
      () => attempt(c1, "select public.create_group('C')"),
      () => attempt(c2, `select public.respond_group_invitation('${id}', true)`),
    ];
    if (i % 2) jobs.reverse();
    const out = await Promise.all(jobs.map((j) => j()));
    winners.add(await one(admin, `select group_name from public.group_members where user_id = ${uid("c")}`));
    if (out.filter((r) => r === "ok").length !== 1 || (await memberships("c")) !== 1) bad++;
    for (const c of [a, c1, c2]) await c.end();
  }
  eq("concurrency", `create and accept at once, one wins (${ROUNDS} rounds, winners ${[...winners].sort()})`, bad, 0);

  // Two invites for the last place; and for the 20th of the hour.
  for (const [label, fill, error] of [
    ["10-person cap", async () => {
      for (let i = 1; i <= 8; i++) {
        await mk(`f${i}`);
        await befriend("a", `f${i}`);
      }
      return 8;
    }, "group_full"],
    ["20 per hour", async () => {
      await admin.query(`insert into public.group_invitation_log (leader_id, invitee_id)
        select ${uid("a")}, ${uid("x")} from generate_series(1, 19)`);
      return 0;
    }, "invite_rate_limited"],
  ]) {
    await reset();
    await mk("a", "x", "y");
    await befriend("a", "x");
    await befriend("a", "y");
    const a1 = await session("a");
    const a2 = await session("a");
    await a1.query("select public.create_group('A')");
    const n = await fill();
    for (let i = 1; i <= n; i++) await invite({ c: a1, n: "a" }, `f${i}`);
    // The first holds its transaction open, so the second must wait and recount.
    await a1.query("begin");
    const first = await invite({ c: a1, n: "a" }, "x");
    let done = false;
    const second = invite({ c: a2, n: "a" }, "y").then((r) => ((done = true), r));
    await sleep(200);
    eq("concurrency", `${label}: second invite waits for the first`, done, false);
    await a1.query("commit");
    eq("concurrency", `${label}: one in, one refused`, [first, await second], ["ok", error]);
    await a1.end();
    await a2.end();
  }

  // Account deletion against an operation in flight, both ways round.
  const scene = async () => {
    await reset();
    await mk("l", "m", "i");
    await befriend("l", "m");
    await befriend("l", "i");
    await befriend("m", "i");
    const l = await session("l");
    const m = await session("m");
    const i = await session("i");
    await l.query("select public.create_group('L')");
    await invite({ c: l, n: "l" }, "m");
    await m.query(`select public.respond_group_invitation('${await invId("l", "m")}', true)`);
    await invite({ c: l, n: "l" }, "i");
    await l.query(`select public.set_group_bookings('[{"group_code":"AAA001"}]')`);
    return { l, m, i, inv: await invId("l", "i"), del: await authAdmin() };
  };
  const memberId = (n) => one(admin, `select member_id from public.group_members where user_id = ${uid(n)}`);
  const ops = {
    "accept": ["i", async (s) => `select public.respond_group_invitation('${s.inv}', true)`],
    "decline": ["i", async (s) => `select public.respond_group_invitation('${s.inv}', false)`],
    "cancel invitation": ["l", async (s) => `select public.cancel_group_invitation('${s.inv}')`],
    "remove member": ["l", async () => `select public.remove_group_member('${await memberId("m")}')`],
    "delete group": ["l", async () => "select public.delete_group()"],
    "leave": ["m", async () => "select public.leave_group()"],
    "opt out": ["m", async () => "select public.set_group_hour('AAA001', false)"],
    "set hours": ["l", async () => `select public.set_group_bookings('[]')`],
    "save queue": ["m", async () => `insert into public.booking_queue (user_id, bookings)
      values (${uid("m")}, '[{"group_code":"BBB001"}]')`],
  };
  const failures = [];
  let runs = 0;
  for (const victim of ["l", "m", "i"]) {
    for (const [name, [actor, sql]] of Object.entries(ops)) {
      if (actor === victim) continue;
      for (const order of ["op first", "deletion first"]) {
        const s = await scene();
        const text = await sql(s);
        const drop = `delete from auth.users where id = ${uid(victim)}`;
        const [first, second] = order === "op first" ? [[s[actor], text], [s.del, drop]] : [[s.del, drop], [s[actor], text]];
        if (first[0] === s.del) await s.del.query("reset role; set role supabase_auth_admin");
        await first[0].query("begin");
        const r1 = await attempt(...first);
        const p2 = attempt(...second);
        await sleep(60);
        const commit = await attempt(first[0], "commit");
        const r2 = await p2;
        runs++;
        const deletion = order === "op first" ? r2 : r1 === "ok" ? commit : r1;
        const other = order === "op first" ? (r1 === "ok" ? commit : r1) : r2;
        if (deletion !== "ok" && deletion !== "COMMIT") failures.push(`${name} / delete ${victim} / ${order}: deletion ${deletion}`);
        if (/deadlock|violates|timeout/.test(other)) failures.push(`${name} / delete ${victim} / ${order}: operation ${other}`);
        if ((await one(admin, `select count(*)::int from auth.users where id = ${uid(victim)}`)) !== 0) failures.push(`${name}: ${victim} survived`);
        for (const c of [s.l, s.m, s.i, s.del]) await c.end();
      }
    }
  }
  eq("concurrency", `account deletion vs operation in flight (${runs} interleavings)`, failures, []);

  // Everything at once, deletions included.
  const errors = [];
  let calls = 0;
  for (let round = 0; round < ROUNDS; round++) {
    const s = await scene();
    const jobs = Object.values(ops).map(([actor, sql]) => sql(s).then((t) => ({ actor, t })));
    const planned = await Promise.all(jobs);
    const extra = [await session("l"), await session("m"), await session("i")];
    const by = { l: [s.l, extra[0]], m: [s.m, extra[1]], i: [s.i, extra[2]] };
    const del2 = await authAdmin();
    const chains = new Map();
    for (const { actor, t } of planned.sort(() => Math.random() - 0.5)) {
      const c = by[actor][Math.random() < 0.5 ? 0 : 1];
      chains.set(c, (chains.get(c) ?? Promise.resolve()).then(async () => {
        const r = await attempt(c, t);
        calls++;
        // A queue saved by an account that no longer exists is refused: expected.
        if (/deadlock|violates foreign|could not/.test(r) && !r.includes("booking_queue_user_id_fkey")) errors.push(r);
      }));
    }
    const victims = ["l", "m", "i"].sort(() => Math.random() - 0.5).slice(0, 2);
    const deletions = [s.del, del2].map(async (c, k) => {
      await sleep(Math.random() * 15);
      const r = await attempt(c, `delete from auth.users where id = ${uid(victims[k])}`);
      calls++;
      if (r !== "ok") errors.push(`deletion: ${r}`);
    });
    await Promise.all([...chains.values(), ...deletions]);
    for (const c of [s.l, s.m, s.i, s.del, del2, ...extra]) await c.end();
  }
  eq("concurrency", `random mix with two deletions (${ROUNDS} rounds, ${calls} calls): no deadlock, no failed deletion`, errors, []);
}

let crashed;
try {
  await server.initialise();
  await server.start();
  for (const part of [compat, atomic, rules, concurrency]) await part();
} catch (e) {
  crashed = e;
} finally {
  await Promise.allSettled(clients.map((c) => c.end()));
  await server.stop().catch(() => {});
  rmSync(dataDir, { recursive: true, force: true });
}

const areas = {};
for (const r of results) {
  const a = (areas[r.area] ??= { total: 0, ok: 0 });
  a.total++;
  if (r.ok) a.ok++;
}
console.table(areas);
const failed = results.filter((r) => !r.ok);
for (const f of failed) console.log(`FAIL [${f.area}] ${f.name}: ${f.detail}`);
console.log(`${results.length - failed.length}/${results.length} checks passed`);
if (crashed) console.log("CRASHED:", crashed.message, crashed.where ?? "", crashed.position ?? "");
process.exit(failed.length || crashed ? 1 : 0);
