import { buildApp } from "./app.js";
import { loadCommits } from "./commits.js";
import { config } from "./config.js";
import { startTracing } from "./tracing.js";

const stopTracing = startTracing();
const app = buildApp();
app.log.info("loaded " + (await loadCommits()) + " commits");
await app.listen({ port: config.port, host: "0.0.0.0" });

process.on("SIGTERM", async () => {
  await app.close();
  await stopTracing();
  process.exit(0);
});
