import Fastify from "fastify";
import { readFile } from "./cloud.js";
import { findCommit, getDiff } from "./commits.js";
import { db } from "./db.js";
import { streamEvents } from "./events.js";
import { askAgent, compareTraces, getGroup, judgeReport, listOwners, updateGroup } from "./groups.js";
import { getFileKey, getRun, listRuns, startRun } from "./runs.js";
import { traceRequests } from "./tracing.js";

const startRunSchema = {
  body: {
    type: "object",
    required: ["commit"],
    properties: { commit: { type: "string", pattern: "^[0-9a-f]{7,40}$" } },
  },
};
const id = { type: "integer", minimum: 1, maximum: 2147483647 };
const updateSchema = {
  body: {
    type: "object",
    additionalProperties: false,
    properties: { status: { enum: ["open", "fixed"] }, owner_id: { type: ["integer", "null"], minimum: 1 } },
  },
};
const verdictSchema = {
  body: { type: "object", required: ["verdict"], properties: { verdict: { enum: ["accepted", "rejected"] } } },
};
const compareSchema = {
  querystring: { type: "object", required: ["run", "test"], properties: { run: id, test: { type: "string" } } },
};
const idSchema = { params: { type: "object", properties: { id } } };
const fileSchema = {
  params: { type: "object", properties: { id, test: { type: "string" }, kind: { enum: ["log", "trace"] } } },
};

type UpdateBody = { Body: { status?: "open" | "fixed"; owner_id?: number | null } };
type VerdictBody = { Body: { verdict: "accepted" | "rejected" } };
type CompareQuery = { Querystring: { run: number; test: string } };
type IdParams = { Params: { id: number } };
type FileParams = { Params: { id: number; test: string; kind: "log" | "trace" } };

export function buildApp(logger = true) {
  const app = Fastify({ logger, forceCloseConnections: true });

  traceRequests(app);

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

  app.get<IdParams>("/runs/:id", { schema: idSchema }, async (request, reply) => {
    const run = await getRun(request.params.id);
    return run ?? reply.code(404).send({ error: "no such run" });
  });

  app.get<IdParams>("/runs/:id/events", { schema: idSchema }, async (request, reply) => {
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

  app.get("/owners", () => listOwners());

  app.get<IdParams>("/groups/:id", { schema: idSchema }, async (request, reply) => {
    const group = await getGroup(request.params.id);
    if (!group) return reply.code(404).send({ error: "no such group" });
    return { ...group, diff: await getDiff(group.first_bad_commit) };
  });

  app.patch<IdParams & UpdateBody>("/groups/:id", { schema: { ...idSchema, ...updateSchema } }, async (request, reply) => {
    const { owner_id } = request.body;
    const owners = await listOwners();
    if (owner_id && !owners.some((o) => o.id === owner_id)) return reply.code(400).send({ error: "no such owner" });
    await updateGroup(request.params.id, request.body);
    const group = await getGroup(request.params.id);
    return group ?? reply.code(404).send({ error: "no such group" });
  });

  app.get<IdParams & CompareQuery>("/groups/:id/compare", { schema: { ...idSchema, ...compareSchema } }, async (request, reply) => {
    const { run, test } = request.query;
    const lines = await compareTraces(request.params.id, run, test);
    return lines ?? reply.code(404).send({ error: "this group does not have that test" });
  });

  app.post<IdParams>("/groups/:id/reports", { schema: idSchema }, async (request, reply) => {
    const group = await getGroup(request.params.id);
    if (!group) return reply.code(404).send({ error: "no such group" });
    const started = await askAgent(group.id, group.first_bad_commit);
    if (!started) return reply.code(409).send({ error: "the agent is already working on this group" });
    return reply.code(202).send(await getGroup(group.id));
  });

  app.patch<IdParams & VerdictBody>("/reports/:id", { schema: { ...idSchema, ...verdictSchema } }, async (request, reply) => {
    const report = await judgeReport(request.params.id, request.body.verdict);
    return report ?? reply.code(404).send({ error: "no such finished report" });
  });

  return app;
}
