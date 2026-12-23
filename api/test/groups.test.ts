import { CreateBucketCommand, PutObjectCommand, S3Client } from "@aws-sdk/client-s3";
import { CreateQueueCommand, SQSClient } from "@aws-sdk/client-sqs";
import { afterAll, beforeAll, expect, test } from "vitest";
import { buildApp } from "../src/app.js";
import { loadCommits } from "../src/commits.js";
import { db } from "../src/db.js";

const app = buildApp(false);
const s3 = new S3Client({ forcePathStyle: true });
const sqs = new SQSClient({});
let runId: number;
let url: string;

function patch(payload: object, path = url) {
  return app.inject({ method: "PATCH", url: path, payload });
}

beforeAll(async () => {
  await loadCommits();
  await s3.send(new CreateBucketCommand({ Bucket: "api-test-logs" }));
  const good = Array.from({ length: 40 }, (_, i) => "good " + i).join("\n") + "\n";
  await s3.send(new PutObjectCommand({ Bucket: "api-test-logs", Key: "good.trace", Body: good }));
  await s3.send(new PutObjectCommand({ Bucket: "api-test-logs", Key: "bad.trace", Body: good.replace("good 20", "bad 20") }));

  const sha = (await db.query("select sha from commits where position = 27")).rows[0].sha;
  runId = (await db.query("insert into runs (commit_sha, total, status) values ($1, 1, 'done') returning id", [sha])).rows[0].id;
  const group = await db.query(
    "insert into failure_groups (signatures, first_bad_commit, first_run_id) values ('{wrong value from div}', $1, $2) returning id",
    [sha, runId],
  );
  url = "/groups/" + group.rows[0].id;
  await db.query(
    `insert into test_results (run_id, test_id, status, seconds, log_key, trace_key, signature, diff_line,
       pass_commit, pass_trace_key, first_bad_commit, group_id)
     values ($1, 'div', 'fail', 0.1, 'x', 'bad.trace', 'wrong value from div', 20, $2, 'good.trace', $2, $3)`,
    [runId, sha, group.rows[0].id],
  );
});
afterAll(async () => {
  await app.close();
  await db.end();
});

test("a run lists its groups", async () => {
  const run = (await app.inject("/runs/" + runId)).json();
  expect(run).toMatchObject({ group_count: 1, new_group_count: 1 });
  expect(run.groups).toMatchObject([{ is_new: true, tests: ["div"], signatures: ["wrong value from div"] }]);
});

test("a group has its failures and the first bad commit's diff", async () => {
  const group = (await app.inject(url)).json();
  expect(group.failures).toMatchObject([{ run_id: runId, test_id: "div", diff_line: 20 }]);
  expect(group.diff).toContain("+++ b/picorv32.v");
  expect((await app.inject("/groups/99999")).statusCode).toBe(404);
});

test("compare returns both traces around the first difference", async () => {
  const lines = (await app.inject(`${url}/compare?run=${runId}&test=div`)).json();
  expect(lines).toMatchObject({ diff_line: 20, start: 8 });
  expect([lines.good[12], lines.bad[12]]).toEqual(["good 20", "bad 20"]);
  expect(lines.good).toHaveLength(24);
  expect((await app.inject(`${url}/compare?run=${runId}&test=add`)).statusCode).toBe(404);
});

test("owner and status can be changed", async () => {
  const owner = (await app.inject("/owners")).json()[0];
  expect((await patch({ owner_id: owner.id })).json().owner_id).toBe(owner.id);
  expect((await patch({ owner_id: null })).json().owner_id).toBe(null);

  const fixed = (await patch({ status: "fixed" })).json();
  expect(fixed.status).toBe("fixed");
  expect(fixed.fixed_commit).toBe(fixed.first_bad_commit);
  expect((await patch({ status: "open" })).json()).toMatchObject({ status: "open", fixed_commit: null });

  expect((await patch({ status: "reopened" })).statusCode).toBe(400);
  expect((await patch({ owner_id: 999 })).statusCode).toBe(400);
  expect((await patch({ status: "open" }, "/groups/99999")).statusCode).toBe(404);
});

test("a report can be asked for once at a time, then judged", async () => {
  await sqs.send(new CreateQueueCommand({ QueueName: "api-test-jobs" }));
  const ask = () => app.inject({ method: "POST", url: url + "/reports" });
  const reply = await ask();
  expect(reply.statusCode).toBe(202);
  const report = reply.json().report;
  expect(report.status).toBe("pending");
  expect((await ask()).statusCode).toBe(409);

  const judge = (verdict: string) => patch({ verdict }, "/reports/" + report.id);
  expect((await judge("accepted")).statusCode).toBe(404);
  await db.query("update agent_reports set status = 'ready' where id = $1", [report.id]);
  expect((await judge("maybe")).statusCode).toBe(400);
  expect((await judge("accepted")).json().verdict).toBe("accepted");
  expect((await app.inject(url)).json().report.verdict).toBe("accepted");
});
