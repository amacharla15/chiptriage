import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getGroup, getOwners, updateGroup } from "../api";
import { AgentReport } from "../components/AgentReport";
import { Diff } from "../components/Diff";
import { TraceCompare } from "../components/TraceCompare";
import { demo } from "../demo";
import { useLoad } from "../useLoad";

export function GroupPage() {
  const id = useParams().id!;
  const { data: group, error, reload } = useLoad(() => getGroup(id), id);
  const owners = useLoad(getOwners, "owners");
  const [chosenTest, setChosenTest] = useState("");
  const [saveError, setSaveError] = useState("");

  if (error) return <p className="error">{error}</p>;
  if (!group) return <p>Loading group {id}...</p>;

  const runIds = [...new Set(group.failures.map((f) => f.run_id))];
  const latest = group.failures.filter((f) => f.run_id === runIds[0]);
  const shown = latest.find((f) => f.test_id === chosenTest) ?? latest[0];
  const earlier = [...new Set(group.failures.map((f) => f.first_bad_commit))].filter((c) => c !== group.first_bad_commit);

  async function save(change: { status?: string; owner_id?: number | null }) {
    try {
      await updateGroup(group!.id, change);
      setSaveError("");
      await reload();
    } catch (e) {
      setSaveError(String(e));
    }
  }

  return (
    <>
      <h1>Group {group.id}: {group.signatures.join(", ")}</h1>
      <div className="toolbar">
        <span className={"status " + group.status}>{group.status}</span>
        {group.fixed_commit && <span className="muted">passes at commit {group.fixed_commit.slice(0, 7)}</span>}
        {!demo && (group.status === "fixed"
          ? <button onClick={() => save({ status: "open" })}>Mark as open</button>
          : <button onClick={() => save({ status: "fixed" })}>Mark as fixed</button>)}
        <label htmlFor="owner">Owner</label>
        <select id="owner" disabled={demo} value={group.owner_id ?? ""} onChange={(e) => save({ owner_id: Number(e.target.value) || null })}>
          <option value="">nobody</option>
          {owners.data?.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
        </select>
      </div>
      {saveError && <p className="error">{saveError}</p>}
      <p>
        Seen in {runIds.map((run, i) => <span key={run}>{i > 0 && ", "}<Link to={"/runs/" + run}>run {run}</Link></span>)}
      </p>

      <h2>Affected tests in run {runIds[0]}</h2>
      <div className="tests">
        {latest.map((f) => (
          <button key={f.test_id} aria-pressed={f === shown} onClick={() => setChosenTest(f.test_id)}>{f.test_id}</button>
        ))}
      </div>

      <h2>Traces of {shown.test_id}: {shown.signature}</h2>
      <TraceCompare groupId={group.id} runId={shown.run_id} test={shown.test_id} />

      <h2>First bad commit</h2>
      <p>
        <code>{group.first_bad_commit.slice(0, 7)}</code> {group.bad_message} <span className="muted">{group.bad_author}</span>
      </p>
      {earlier.length > 0 && (
        <p className="muted">
          This group was seen before with another first bad commit: {earlier.map((c) => c.slice(0, 7)).join(", ")}.
          The same signature can have a different cause.
        </p>
      )}
      <Diff text={group.diff} />

      {!demo && <AgentReport groupId={group.id} report={group.report} reload={reload} />}
    </>
  );
}
