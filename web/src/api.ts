export type Commit = { sha: string; position: number; message: string; author: string };

export type Run = {
  id: number;
  commit_sha: string;
  message: string;
  author: string;
  status: "running" | "done" | "error";
  total: number;
  passed: number;
  failed: number;
  created_at: string;
  finished_at: string | null;
};

export type Result = { test_id: string; status: string; seconds: number };
export type RunDetail = Run & { tests: string[]; results: Result[] };

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const reply = await fetch("/api" + path, {
    method,
    headers: body ? { "content-type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await reply.text();
  if (!reply.ok) throw new Error(text || "The server answered " + reply.status);
  return JSON.parse(text);
}

export const getCommits = () => call<Commit[]>("/commits");
export const getRuns = () => call<Run[]>("/runs");
export const getRun = (id: string) => call<RunDetail>("/runs/" + id);
export const startRun = (commit: string) => call<RunDetail>("/runs", "POST", { commit });
