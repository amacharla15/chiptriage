import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getCommits, getRuns, startRun } from "../api";
import { demo } from "../demo";
import { useLoad } from "../useLoad";

export function RunsPage() {
  const runs = useLoad(getRuns, "runs");
  const commits = useLoad(getCommits, "commits");
  const [chosen, setChosen] = useState("");
  const [error, setError] = useState("");
  const navigate = useNavigate();
  const commit = chosen || commits.data?.[0]?.sha || "";
  const busy = runs.data?.some((run) => run.status === "running" || run.status === "grouping");

  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(runs.reload, 1000);
    return () => clearInterval(timer);
  }, [busy, runs.reload]);

  async function start() {
    try {
      const run = await startRun(commit);
      navigate("/runs/" + run.id);
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <>
      <h1>Runs</h1>
      {!demo && <div className="toolbar">
        <label htmlFor="commit">Commit</label>
        <select id="commit" value={commit} onChange={(e) => setChosen(e.target.value)}>
          {commits.data?.map((c) => (
            <option key={c.sha} value={c.sha}>
              {c.sha.slice(0, 7)} {c.message}
            </option>
          ))}
        </select>
        <button onClick={start} disabled={!commit}>Run 45 tests</button>
      </div>}
      {(error || runs.error || commits.error) && <p className="error">{error || runs.error || commits.error}</p>}
      {runs.data?.length === 0 && <p>No runs yet. Pick a commit and start one.</p>}
      {!!runs.data?.length && (
        <table>
          <thead>
            <tr><th>Run</th><th>Commit</th><th>Change</th><th className="number">Pass</th><th className="number">Fail</th><th>Groups</th><th>Started</th></tr>
          </thead>
          <tbody>
            {runs.data.map((run) => (
              <tr key={run.id}>
                <td><Link to={"/runs/" + run.id}>#{run.id}</Link></td>
                <td><code>{run.commit_sha.slice(0, 7)}</code></td>
                <td>{run.message} <span className="muted">{run.author}</span></td>
                <td className="number">{run.passed}</td>
                <td className={run.failed ? "number bad" : "number"}>{run.failed}</td>
                <td>
                  {run.group_count || "none"}
                  {run.new_group_count > 0 && <strong> ({run.new_group_count} new)</strong>}
                </td>
                <td>{run.status === "done" ? new Date(run.created_at).toLocaleString() : run.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
