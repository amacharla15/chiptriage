import path from "node:path";

const root = path.resolve(import.meta.dirname, "../..");

export const config = {
  port: Number(process.env.PORT ?? 3000),
  databaseUrl: process.env.DATABASE_URL ?? "postgres://chip:chip@localhost:5432/chiptriage",
  queue: process.env.JOBS_QUEUE ?? "chiptriage-jobs",
  table: process.env.EVENTS_TABLE ?? "chiptriage-events",
  bucket: process.env.LOGS_BUCKET ?? "chiptriage-logs",
  historyDir: process.env.HISTORY_DIR ?? path.join(root, "data/history"),
  testsDir: process.env.TESTS_DIR ?? path.join(root, "sim/build"),
};
