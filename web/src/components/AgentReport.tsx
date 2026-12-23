import { useEffect, useState } from "react";
import { askAgent, judgeReport, type Report } from "../api";

type Props = { groupId: number; report: Report | null; reload: () => Promise<void> };

export function AgentReport({ groupId, report, reload }: Props) {
  const [error, setError] = useState("");
  const pending = report?.status === "pending";

  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(reload, 1000);
    return () => clearInterval(timer);
  }, [pending, reload]);

  async function act(action: () => Promise<unknown>) {
    try {
      await action();
      setError("");
      await reload();
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <section className="report">
      <h2>Agent report</h2>
      {error && <p className="error">{error}</p>}
      {pending && <p>The agent is reading the trace, the log and the diff...</p>}
      {report?.status === "failed" && <p className="error">The agent has no report. {report.error}</p>}
      {report?.status === "ready" && (
        <>
          <p>{report.cause}</p>
          <p>Blames <code>{report.file}:{report.line}</code></p>
          <p>Evidence, checked against the log and traces:</p>
          <pre>{report.evidence.map((line, i) => <span key={i} className="line">{line}</span>)}</pre>
          {report.rejected_lines > 0 && (
            <p className="muted">{report.rejected_lines} evidence line(s) removed because they are not in the log or traces.</p>
          )}
          <div className="toolbar">
            <button aria-pressed={report.verdict === "accepted"} onClick={() => act(() => judgeReport(report.id, "accepted"))}>Accept</button>
            <button aria-pressed={report.verdict === "rejected"} onClick={() => act(() => judgeReport(report.id, "rejected"))}>Reject</button>
            {report.verdict && <span>You {report.verdict} this report.</span>}
          </div>
        </>
      )}
      {!pending && <button onClick={() => act(() => askAgent(groupId))}>{report ? "Ask again" : "Ask the agent"}</button>}
    </section>
  );
}
