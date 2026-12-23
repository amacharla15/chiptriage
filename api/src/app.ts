import Fastify from "fastify";
import { readFile } from "./cloud.js";
import { findCommit } from "./commits.js";
import { db } from "./db.js";
import { streamEvents } from "./events.js";
import { getFileKey, getRun, listRuns, startRun } from "./runs.js";

const startRunSchema = {
  body: {
    type: "object",
    required: ["commit"],
    properties: { commit: { type: "string", pattern: "^[0-9a-f]{7,40}$" } },
  },
};
const id = { type: "integer", minimum: 1, maximum: 2147483647 };
const runSchema = { params: { type: "object", properties: { id } } };
const fileSchema = {
  params: { type: "object", properties: { id, test: { type: "string" }, kind: { enum: ["log", "trace"] } } },
};

type RunParams = { Params: { id: number } };
type FileParams = { Params: { id: number; test: string; kind: "log" | "trace" } };

export function buildApp(logger = true) {
  const app = Fastify({ logger, forceCloseConnections: true });

  app.get("/health", async () => {
    await db.query("select 1");
    return { ok: true };
  });

  app.get("/commits", async () => {
    const { rows } = await db.query("select * from commits order by position desc");
    return rows;
  });

  app.get("/runs", () => listRuns());

  app.post<{ Body: { commit: string } }>("/runs", { schema: startRunSchema }, async (request, reply) => {
    const sha = await findCommit(request.body.commit);
    if (!sha) return reply.code(404).send({ error: "no such commit" });
    const runId = await startRun(sha);
    return reply.code(201).send(await getRun(runId));
  });

  app.get<RunParams>("/runs/:id", { schema: runSchema }, async (request, reply) => {
    const run = await getRun(request.params.id);
    return run ?? reply.code(404).send({ error: "no such run" });
  });

  app.get<RunParams>("/runs/:id/events", { schema: runSchema }, async (request, reply) => {
    if (!(await getRun(request.params.id))) return reply.code(404).send({ error: "no such run" });
    reply.hijack();
    reply.raw.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache" });
    try {
      await streamEvents(request.params.id, reply.raw);
    } catch (error) {
      request.log.error(error); // the browser reconnects by itself
    }
    reply.raw.end();
  });

  app.get<FileParams>("/runs/:id/tests/:test/:kind", { schema: fileSchema }, async (request, reply) => {
    const { id, test, kind } = request.params;
    const key = await getFileKey(id, test, kind);
    const text = key && (await readFile(key));
    if (text === null) return reply.code(404).send({ error: "no such file" });
    return reply.type("text/plain").send(text);
  });

  return app;
}
