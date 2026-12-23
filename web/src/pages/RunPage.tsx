import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { getRun } from "../api";
import { demo } from "../demo";
import { replayRun, watchRun } from "../live";
import { GroupTable } from "../components/GroupTable";
import { TestGrid } from "../components/TestGrid";
import { useLoad } from "../useLoad";

export function RunPage() {
  const id = useParams().id!;
  const { data: run, error, reload } = useLoad(() => getRun(id), id);
  const [live, setLive] = useState<Record<string, string>>({});
  const [replaying, setReplaying] = useState(false);
  const running = replaying || run?.status === "running" || run?.status === "grouping";

  useEffect(() => {
    if (!running) return;
    const watch = demo ? replayRun : watchRun;
    const stop = watch(
      id,
      (event) => setLive((old) => ({ ...old, [event.test_id]: event.status })),
      () => {
        setReplaying(false);
        reload();
      },
    );
    return () => {
      stop();
      setLive({});
    };
  }, [id, running, reload]);

  if (error) return <p className="error">{error}</p>;
  if (!run) return <p>Loading run {id}...</p>;

  const statuses = { ...live };
  if (!replaying) for (const result of run.results) statuses[result.test_id] = result.status;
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
      {demo && <button onClick={() => setReplaying(true)} disabled={replaying}>Replay this run at quarter speed</button>}
      <TestGrid runId={run.id} tests={run.tests} statuses={statuses} />
      {!running && <GroupTable groups={run.groups} />}
    </>
  );
}
