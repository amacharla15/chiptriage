import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { config } from "./config.js";
import { db } from "./db.js";

const run = promisify(execFile);

export async function git(...args: string[]) {
  const all = ["-c", "safe.directory=*", "-C", config.historyDir, ...args];
  const { stdout } = await run("git", all, { maxBuffer: 10_000_000 });
  return stdout;
}

// copies the git history into Postgres
export async function loadCommits() {
  const log = await git("log", "--reverse", "--format=%H%x09%an%x09%aI%x09%s", "main");
  const lines = log.trim().split("\n");
  for (const [position, line] of lines.entries()) {
    const [sha, author, date, message] = line.split("\t");
    await db.query(
      `insert into commits (sha, position, author, committed_at, message)
       values ($1, $2, $3, $4, $5) on conflict (sha) do nothing`,
      [sha, position, author, date, message],
    );
  }
  return lines.length;
}

export function getDiff(sha: string) {
  return git("show", "--format=", sha);
}

export async function findCommit(sha: string): Promise<string | null> {
  const { rows } = await db.query("select sha from commits where starts_with(sha, $1) limit 2", [sha]);
  return rows.length === 1 ? rows[0].sha : null;
}
