export function Diff({ text }: { text: string }) {
  const lines = text.trimEnd().split("\n");
  const kind = (line: string) => {
    if (line.startsWith("+") && !line.startsWith("+++")) return " added";
    if (line.startsWith("-") && !line.startsWith("---")) return " removed";
    return line.startsWith("@@") ? " hunk" : "";
  };
  return (
    <pre className="diff" tabIndex={0} aria-label="Commit diff">
      {lines.map((line, i) => <span key={i} className={"line" + kind(line)}>{line || " "}</span>)}
    </pre>
  );
}
