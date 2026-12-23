import { readdir } from "node:fs/promises";
import { sendJobs } from "./cloud.js";
import { config } from "./config.js";
import { db } from "./db.js";
import { getRunGroups } from "./groups.js";

const RUN_COLUMNS = `
  select r.id, r.commit_sha, c.message, c.author, c.position, r.status, r.total, r.created_at, r.finished_at,
    count(t.test_id) filter (where t.status = 'pass')::int as passed,
    count(t.test_id) filter (where t.status <> 'pass')::int as failed,
    count(distinct t.group_id)::int as group_count,
    (select count(*)::int from failure_groups g where g.first_run_id = r.id) as new_group_count
  from runs r
  join commits c on c.sha = r.commit_sha
  left join test_results t on t.run_id = r.id`;

export async function testNames() {
  const files = await readdir(config.testsDir);
  return files.filter((f) => f.endsWith(".hex")).map((f) => f.slice(0, -4)).sort();
}

export async function startRun(sha: string) {
  const tests = await testNames();
  if (tests.length === 0) throw new Error("no tests found, run sim/setup.sh first");
  const { rows } = await db.query("insert into runs (commit_sha, total) values ($1, $2) returning id", [
    sha,
    tests.length,
  ]);
  const id: number = rows[0].id;
  try {
    await sendJobs(tests.map((test) => ({ run_id: id, commit: sha, test_id: test })));
  } catch (error) {
    await db.query("update runs set status = 'error', finished_at = now() where id = $1", [id]);
    throw error;
  }
  return id;
}

export async function listRuns() {
  const { rows } = await db.query(RUN_COLUMNS + " group by r.id, c.sha order by r.id desc limit 100");
  return rows;
}

export async function getRun(id: number) {
  const { rows } = await db.query(RUN_COLUMNS + " where r.id = $1 group by r.id, c.sha", [id]);
  if (rows.length === 0) return null;
  const results = await db.query(
    "select test_id, status, seconds, finished_at from test_results where run_id = $1 order by test_id",
    [id],
  );
  return { ...rows[0], tests: await testNames(), results: results.rows, groups: await getRunGroups(id) };
}

export async function getFileKey(id: number, test: string, kind: "log" | "trace") {
  const { rows } = await db.query("select log_key, trace_key from test_results where run_id = $1 and test_id = $2", [
    id,
    test,
  ]);
  if (rows.length === 0) return null;
  return kind === "log" ? rows[0].log_key : rows[0].trace_key;
}
