import { readFile } from "node:fs/promises";
import pg from "pg";

const server = "postgres://chip:chip@localhost:5432/";

export default async function setup() {
  const admin = new pg.Client(server + "chiptriage");
  await admin.connect();
  await admin.query("drop database if exists api_test with (force)");
  await admin.query("create database api_test");
  await admin.end();

  const db = new pg.Client(server + "api_test");
  await db.connect();
  await db.query(await readFile(import.meta.dirname + "/../../db/schema.sql", "utf8"));
  await db.end();
}
