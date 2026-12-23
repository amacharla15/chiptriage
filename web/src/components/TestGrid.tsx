import { demo, logUrl } from "../demo";

type Props = { runId: number; tests: string[]; statuses: Record<string, string> };

export function TestGrid({ runId, tests, statuses }: Props) {
  return (
    <ul className="grid">
      {tests.map((test) => {
        const status = statuses[test] ?? "waiting";
        // the demo only has the logs of failed tests
        const hasLog = !["waiting", "running", demo && "pass"].includes(status);
        const text = <><span>{test}</span><small>{status}</small></>;
        return (
          <li key={test} className={"tile " + status} data-test={test}>
            {hasLog ? <a href={logUrl(runId, test)} title="Open the log">{text}</a> : <div>{text}</div>}
          </li>
        );
      })}
    </ul>
  );
}
