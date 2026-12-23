import { CreateTableCommand, DynamoDBClient, PutItemCommand } from "@aws-sdk/client-dynamodb";
import { afterAll, beforeAll, expect, test } from "vitest";
import { buildApp } from "../src/app.js";
import { loadCommits } from "../src/commits.js";
import { config } from "../src/config.js";
import { db } from "../src/db.js";

const app = buildApp(false);
const dynamo = new DynamoDBClient({});
const TableName = "api-test-events-" + Date.now();
let runId: number;

function addEvent(time: string, test: string, status: string) {
  const Item = { run_id: { S: String(runId) }, event_id: { S: time + "#" + test }, test_id: { S: test }, status: { S: status } };
  return dynamo.send(new PutItemCommand({ TableName, Item }));
}

beforeAll(async () => {
  config.table = TableName;
  await dynamo.send(
    new CreateTableCommand({
      TableName,
      BillingMode: "PAY_PER_REQUEST",
      AttributeDefinitions: ["run_id", "event_id"].map((AttributeName) => ({ AttributeName, AttributeType: "S" as const })),
      KeySchema: [
        { AttributeName: "run_id", KeyType: "HASH" },
        { AttributeName: "event_id", KeyType: "RANGE" },
      ],
    }),
  );
  await loadCommits();
  const { rows } = await db.query("insert into runs (commit_sha, total) select sha, 1 from commits limit 1 returning id");
  runId = rows[0].id;
});
afterAll(async () => {
  await app.close();
  await db.end();
});

test("the stream sends old events, then new ones, then done", async () => {
  await addEvent("2026-01-01T00:00:01", "add", "running");
  const reply = app.inject(`/runs/${runId}/events`);
  await new Promise((resolve) => setTimeout(resolve, 500));
  await addEvent("2026-01-01T00:00:02", "add", "pass");
  await db.query("update runs set status = 'done' where id = $1", [runId]);

  const { headers, body } = await reply;
  expect(headers["content-type"]).toBe("text/event-stream");
  expect(body.trim().split("\n\n")).toEqual([
    'data: {"test_id":"add","status":"running","time":"2026-01-01T00:00:01"}',
    'data: {"test_id":"add","status":"pass","time":"2026-01-01T00:00:02"}',
    "event: done\ndata: {}",
  ]);
});

test("an unknown run has no stream", async () => {
  expect((await app.inject("/runs/99999/events")).statusCode).toBe(404);
});
