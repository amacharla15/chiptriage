import { compareTraces } from "../api";
import { useLoad } from "../useLoad";

type Props = { groupId: number; runId: number; test: string };

export function TraceCompare({ groupId, runId, test }: Props) {
  const { data, error } = useLoad(() => compareTraces(groupId, runId, test), `${groupId}/${runId}/${test}`);
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p>Loading traces...</p>;

  const side = (title: string, mine: string[], other: string[]) => (
    <figure className="trace">
      <figcaption>{title}</figcaption>
      <pre tabIndex={0} aria-label={title}>
        <span className="line muted">{"line".padEnd(7) + "pc       instr    reg value"}</span>
        {mine.map((text, i) => {
          const number = data.start + i;
          const kind = number === data.diff_line ? " first" : text !== other[i] ? " changed" : "";
          return <span key={i} className={"line" + kind}>{String(number + 1).padEnd(7) + text}</span>;
        })}
      </pre>
    </figure>
  );

  return (
    <div className="traces">
      {side("Last pass, commit " + data.pass_commit.slice(0, 7), data.good, data.bad)}
      {side("This failure, run " + runId, data.bad, data.good)}
    </div>
  );
}
