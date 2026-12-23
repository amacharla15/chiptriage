import pg from "pg";
import { config } from "./config.js";

export const db = new pg.Pool({ connectionString: config.databaseUrl });
db.on("error", (error) => console.error("database connection lost:", error.message));
