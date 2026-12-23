type Props = { runId: number; tests: string[]; statuses: Record<string, string> };

export function TestGrid({ runId, tests, statuses }: Props) {
  return (
    <ul className="grid">
      {tests.map((test) => {
        const status = statuses[test] ?? "waiting";
        const finished = status !== "waiting" && status !== "running";
        const text = <><span>{test}</span><small>{status}</small></>;
        return (
          <li key={test} className={"tile " + status} data-test={test}>
            {finished ? <a href={`/api/runs/${runId}/tests/${test}/log`} title="Open the log">{text}</a> : <div>{text}</div>}
          </li>
        );
      })}
    </ul>
  );
}
