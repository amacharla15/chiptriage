import { CreateBucketCommand, PutObjectCommand, S3Client } from "@aws-sdk/client-s3";
import { CreateQueueCommand, DeleteQueueCommand, PurgeQueueCommand, ReceiveMessageCommand, SQSClient } from "@aws-sdk/client-sqs";
import { afterAll, beforeAll, beforeEach, expect, test } from "vitest";
import { buildApp } from "../src/app.js";
import { loadCommits } from "../src/commits.js";
import { db } from "../src/db.js";

const app = buildApp(false);
const sqs = new SQSClient({});
const s3 = new S3Client({ forcePathStyle: true });
let QueueUrl: string;
let sha: string;

async function makeQueue() {
  QueueUrl = (await sqs.send(new CreateQueueCommand({ QueueName: "api-test-jobs" }))).QueueUrl!;
}

async function queuedJobs() {
  const jobs: any[] = [];
  while (true) {
    const reply = await sqs.send(new ReceiveMessageCommand({ QueueUrl, MaxNumberOfMessages: 10 }));
    if (!reply.Messages?.length) return jobs;
    jobs.push(...reply.Messages.map((m) => JSON.parse(m.Body!)));
  }
}

function startRun(commit: string) {
  return app.inject({ method: "POST", url: "/runs", payload: { commit } });
}

beforeAll(async () => {
  await makeQueue();
  await s3.send(new CreateBucketCommand({ Bucket: "api-test-logs" }));
  await loadCommits();
  sha = (await app.inject("/commits")).json()[0].sha;
});
beforeEach(() => sqs.send(new PurgeQueueCommand({ QueueUrl })));
afterAll(async () => {
  await app.close();
  await db.end();
});

test("commits come back newest first, and loading them again adds nothing", async () => {
  await loadCommits();
  const commits = (await app.inject("/commits")).json();
  expect(commits.map((c: any) => c.position)).toEqual([...commits.keys()].reverse());
  expect(commits).toHaveLength(40);
});

test("starting a run queues one job per test", async () => {
  const reply = await startRun(sha);
  expect(reply.statusCode).toBe(201);
  const run = reply.json();
  expect(run).toMatchObject({ commit_sha: sha, status: "running", total: 45, passed: 0, failed: 0 });

  const jobs = await queuedJobs();
  expect(jobs.map((j) => j.test_id).sort()).toEqual(run.tests);
  expect(new Set(jobs.map((j) => j.test_id)).size).toBe(45);
  expect(jobs.every((j) => j.commit === sha && j.run_id === run.id)).toBe(true);
});

test("a short commit id works, a wrong one does not", async () => {
  expect((await startRun(sha.slice(0, 8))).statusCode).toBe(201);
  expect((await startRun("0000000")).statusCode).toBe(404);
  expect((await startRun("main")).statusCode).toBe(400);
});

test("a run counts passes and failures and serves the saved files", async () => {
  const { id } = (await startRun(sha)).json();
  await db.query(
    `insert into test_results (run_id, test_id, status, seconds, log_key, trace_key)
     values ($1, 'add', 'pass', 0.1, 'a.log', 'a.trace'), ($1, 'div', 'fail', 0.1, 'd.log', 'd.trace'),
            ($1, 'lh', 'hang', 0.1, 'l.log', 'l.trace')`,
    [id],
  );
  await s3.send(new PutObjectCommand({ Bucket: "api-test-logs", Key: "d.log", Body: "div..ERROR" }));

  const run = (await app.inject("/runs/" + id)).json();
  expect(run).toMatchObject({ passed: 1, failed: 2 });
  expect(run.results.map((r: any) => r.test_id)).toEqual(["add", "div", "lh"]);
  expect((await app.inject("/runs")).json()[0].id).toBe(id);

  expect((await app.inject(`/runs/${id}/tests/div/log`)).body).toBe("div..ERROR");
  expect((await app.inject(`/runs/${id}/tests/div/trace`)).statusCode).toBe(404);
  expect((await app.inject(`/runs/${id}/tests/sub/log`)).statusCode).toBe(404);
  expect((await app.inject("/runs/99999")).statusCode).toBe(404);
});

test("a run is marked as an error when the queue is down", async () => {
  await sqs.send(new DeleteQueueCommand({ QueueUrl }));
  expect((await startRun(sha)).statusCode).toBe(500);
  expect((await app.inject("/runs")).json()[0].status).toBe("error");
  await makeQueue();
});
