import { DynamoDBClient, QueryCommand } from "@aws-sdk/client-dynamodb";
import type { ServerResponse } from "node:http";
import { setTimeout as sleep } from "node:timers/promises";
import { config } from "./config.js";
import { db } from "./db.js";

const dynamo = new DynamoDBClient({});

export async function readEvents(runId: number) {
  const reply = await dynamo.send(
    new QueryCommand({
      TableName: config.table,
      KeyConditionExpression: "run_id = :run",
      ExpressionAttributeValues: { ":run": { S: String(runId) } },
      ConsistentRead: true,
    }),
  );
  return (reply.Items ?? []).map((item) => ({
    id: item.event_id.S!,
    time: item.event_id.S!.split("#")[0],
    test_id: item.test_id.S!,
    status: item.status.S!,
  }));
}

async function isRunning(runId: number) {
  const { rows } = await db.query("select status from runs where id = $1", [runId]);
  return rows[0].status === "running" || rows[0].status === "grouping";
}

// sends every event of the run, old ones first, then "done" when the run is over
export async function streamEvents(runId: number, out: ServerResponse) {
  const sent = new Set<string>();
  while (!out.closed) {
    // ask before reading events, so the last events are not missed
    const running = await isRunning(runId);
    for (const event of await readEvents(runId)) {
      if (sent.has(event.id)) continue;
      sent.add(event.id);
      out.write("data: " + JSON.stringify({ test_id: event.test_id, status: event.status, time: event.time }) + "\n\n");
    }
    if (!running) {
      out.write("event: done\ndata: {}\n\n");
      return;
    }
    await sleep(300);
  }
}
