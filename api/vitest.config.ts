import { defineConfig } from "vitest/config";

// the tests use the postgres and moto containers, with their own database and queue
export default defineConfig({
  test: {
    fileParallelism: false,
    globalSetup: "./test/setup.ts",
    env: {
      DATABASE_URL: "postgres://chip:chip@localhost:5432/api_test",
      JOBS_QUEUE: "api-test-jobs",
      LOGS_BUCKET: "api-test-logs",
      EVENTS_TABLE: "api-test-events",
      AWS_ENDPOINT_URL: "http://localhost:5001",
      AWS_REGION: "us-east-1",
      AWS_ACCESS_KEY_ID: "local",
      AWS_SECRET_ACCESS_KEY: "local",
    },
  },
});
