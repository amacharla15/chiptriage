import { demo, savedFile } from "./demo";

export type Commit = { sha: string; position: number; message: string; author: string };

export type Run = {
  id: number;
  commit_sha: string;
  message: string;
  author: string;
  status: "running" | "grouping" | "done" | "error";
  total: number;
  passed: number;
  failed: number;
  group_count: number;
  new_group_count: number;
  created_at: string;
  finished_at: string | null;
};

export type Result = { test_id: string; status: string; seconds: number };
export type RunGroup = {
  id: number;
  status: string;
  first_bad_commit: string;
  owner: string | null;
  is_new: boolean;
  signatures: string[];
  tests: string[];
};
export type RunDetail = Run & { tests: string[]; results: Result[]; groups: RunGroup[] };

export type Failure = {
  run_id: number;
  test_id: string;
  status: string;
  signature: string;
  commit_sha: string;
  first_bad_commit: string;
};
export type Report = {
  id: number;
  status: "pending" | "ready" | "failed";
  cause: string;
  file: string;
  line: number;
  evidence: string[];
  rejected_lines: number;
  error: string | null;
  verdict: "accepted" | "rejected" | null;
};
export type Group = {
  id: number;
  signatures: string[];
  status: "open" | "fixed" | "reopened";
  owner_id: number | null;
  first_bad_commit: string;
  fixed_commit: string | null;
  bad_message: string;
  bad_author: string;
  failures: Failure[];
  report: Report | null;
};
export type GroupDetail = Group & { diff: string };
export type Owner = { id: number; name: string };
export type Compare = { diff_line: number; pass_commit: string; start: number; good: string[]; bad: string[] };

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const reply = await fetch(demo ? savedFile(path) : "/api" + path, {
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

export const getOwners = () => call<Owner[]>("/owners");
export const getGroup = (id: string) => call<GroupDetail>("/groups/" + id);
export const updateGroup = (id: number, change: { status?: string; owner_id?: number | null }) =>
  call<Group>("/groups/" + id, "PATCH", change);
export const compareTraces = (id: number, run: number, test: string) =>
  call<Compare>(`/groups/${id}/compare?run=${run}&test=${test}`);
export const askAgent = (id: number) => call<Group>(`/groups/${id}/reports`, "POST");
export const judgeReport = (id: number, verdict: string) => call<Report>("/reports/" + id, "PATCH", { verdict });
