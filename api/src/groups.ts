import { readFile } from "./cloud.js";
import { db } from "./db.js";

const LINES_AROUND = 12;

export async function listOwners() {
  const { rows } = await db.query("select id, name from owners order by name");
  return rows;
}

export async function getRunGroups(runId: number) {
  const { rows } = await db.query(
    `select g.id, g.status, t.first_bad_commit, o.name as owner, g.first_run_id = $1 as is_new,
       array_agg(distinct t.signature) as signatures, array_agg(t.test_id order by t.test_id) as tests
     from test_results t join failure_groups g on g.id = t.group_id left join owners o on o.id = g.owner_id
     where t.run_id = $1 group by g.id, o.name, t.first_bad_commit order by g.id`,
    [runId],
  );
  return rows;
}

export async function getGroup(id: number) {
  const { rows } = await db.query(
    `select g.*, c.message as bad_message, c.author as bad_author, c.committed_at as bad_date
     from failure_groups g join commits c on c.sha = g.first_bad_commit where g.id = $1`,
    [id],
  );
  if (rows.length === 0) return null;
  const failures = await db.query(
    `select t.run_id, t.test_id, t.status, t.signature, t.diff_line, t.pass_commit, t.first_bad_commit,
       r.commit_sha
     from test_results t join runs r on r.id = t.run_id
     where t.group_id = $1 order by t.run_id desc, t.test_id`,
    [id],
  );
  return { ...rows[0], failures: failures.rows };
}

export async function updateGroup(id: number, change: { status?: "open" | "fixed"; owner_id?: number | null }) {
  if (change.owner_id !== undefined) {
    await db.query("update failure_groups set owner_id = $2 where id = $1", [id, change.owner_id]);
  }
  if (change.status === "open") {
    await db.query("update failure_groups set status = 'open', fixed_commit = null where id = $1", [id]);
  }
  if (change.status === "fixed") {
    // fixed after the newest commit it was seen on, so a failure on any later commit reopens it
    await db.query(
      `update failure_groups set status = 'fixed', fixed_commit = (
         select c.sha from test_results t join runs r on r.id = t.run_id join commits c on c.sha = r.commit_sha
         where t.group_id = $1 order by c.position desc limit 1) where id = $1`,
      [id],
    );
  }
}

// the lines around the first difference, from the last passing trace and the failing one
export async function compareTraces(groupId: number, runId: number, test: string) {
  const { rows } = await db.query(
    "select * from test_results where group_id = $1 and run_id = $2 and test_id = $3",
    [groupId, runId, test],
  );
  if (rows.length === 0) return null;
  const { diff_line, pass_commit, trace_key, pass_trace_key } = rows[0];
  const files = await Promise.all([readFile(pass_trace_key), readFile(trace_key)]);
  const start = Math.max(0, diff_line - LINES_AROUND);
  const [good, bad] = files.map((text) => text?.trimEnd().split("\n").slice(start, diff_line + LINES_AROUND) ?? []);
  return { diff_line, pass_commit, start, good, bad };
}
