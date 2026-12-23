import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { getRun } from "../api";
import { GroupTable } from "../components/GroupTable";
import { TestGrid } from "../components/TestGrid";
import { useLoad } from "../useLoad";

export function RunPage() {
  const id = useParams().id!;
  const { data: run, error, reload } = useLoad(() => getRun(id), id);
  const [live, setLive] = useState<Record<string, string>>({});
  const running = run?.status === "running" || run?.status === "grouping";

  useEffect(() => {
    if (!running) return;
    const source = new EventSource("/api/runs/" + id + "/events");
    source.onmessage = (message) => {
      const event = JSON.parse(message.data);
      setLive((old) => ({ ...old, [event.test_id]: event.status }));
    };
    source.addEventListener("done", () => {
      source.close();
      reload();
    });
    return () => {
      source.close();
      setLive({});
    };
  }, [id, running, reload]);

  if (error) return <p className="error">{error}</p>;
  if (!run) return <p>Loading run {id}...</p>;

  const statuses = { ...live };
  for (const result of run.results) statuses[result.test_id] = result.status;
  const all = Object.values(statuses);
  const passed = all.filter((s) => s === "pass").length;
  const failed = all.filter((s) => s !== "pass" && s !== "running").length;

  return (
    <>
      <h1>Run {run.id}</h1>
      <p><code>{run.commit_sha.slice(0, 7)}</code> {run.message} <span className="muted">{run.author}</span></p>
      <p className="counts" aria-live="polite">
        <strong>{passed}</strong> passed, <strong className={failed ? "bad" : ""}>{failed}</strong> failed
        {running && (passed + failed < run.total ? `, ${run.total - passed - failed} to go` : ". Grouping the failures...")}
        {run.status === "error" && <span className="error"> This run broke before it finished.</span>}
      </p>
      <TestGrid runId={run.id} tests={run.tests} statuses={statuses} />
      {!running && <GroupTable groups={run.groups} />}
    </>
  );
}
