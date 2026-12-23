import { Link } from "react-router-dom";
import type { RunGroup } from "../api";

export function GroupTable({ groups }: { groups: RunGroup[] }) {
  if (groups.length === 0) return <p>No failure groups in this run.</p>;
  return (
    <>
      <h2>Failure groups</h2>
      <table>
        <thead>
          <tr><th>Group</th><th>What went wrong</th><th>Tests</th><th>First bad commit</th><th>Owner</th><th>Status</th></tr>
        </thead>
        <tbody>
          {groups.map((group) => (
            <tr key={group.id}>
              <td><Link to={"/groups/" + group.id}>Group {group.id}</Link></td>
              <td>{group.signatures.map((s) => <div key={s}>{s}</div>)}</td>
              <td title={group.tests.join(" ")}>
                {group.tests.slice(0, 5).join(", ")}{group.tests.length > 5 && ` and ${group.tests.length - 5} more`}
              </td>
              <td><code>{group.first_bad_commit.slice(0, 7)}</code></td>
              <td>{group.owner ?? "nobody"}</td>
              <td><span className={"status " + group.status}>{group.status}</span>{group.is_new && " new"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
