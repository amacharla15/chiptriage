# Asks an LLM what broke a test, and checks the answer.
import json
import os
import re
import urllib.error
import urllib.request

LINES_AROUND = 12
LOG_LINES = 60

INSTRUCTIONS = """You help chip engineers. A Verilog change broke a RISC-V processor test.
You get the failure signature, trace lines around the first difference, the test log, and the diff of the commit
that broke it. The diff also has harmless edits. Find the one changed line that caused the failure.

Trace lines are: pc instruction register value.
Diff lines start with their line number in the new file.

Answer with JSON only:
{"cause": "one or two sentences", "file": "path from the diff", "line": new-file line number of the bad line,
 "evidence": ["lines copied exactly from the log or the traces, without any label"]}"""


class BadReport(Exception):
    pass


def number_diff(diff):
    # returns the diff with new-file line numbers, and the set of (file, line) that it shows
    text = []
    places = set()
    file = None
    line = 0
    for row in diff.splitlines():
        start = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", row)
        if row.startswith("+++ b/"):
            file = row[6:]
            text.append("file " + file)
        elif start:
            line = int(start.group(1))
            text.append("...")
        elif file and row[:1] in ("+", " "):
            text.append(str(line).rjust(5) + " " + row)
            places.add((file, line))
            line += 1
        elif file and row.startswith("-"):
            text.append("      " + row)
    return "\n".join(text), places


def build_prompt(signature, diff_line, good, bad, log, diff):
    start = max(0, diff_line - LINES_AROUND)
    end = diff_line + LINES_AROUND
    parts = [
        ("Signature", signature),
        ("First different line, passing trace", "\n".join(good[diff_line:diff_line + 1])),
        ("First different line, failing trace", "\n".join(bad[diff_line:diff_line + 1])),
        ("Passing trace", "\n".join(good[start:end])),
        ("Failing trace", "\n".join(bad[start:end])),
        ("Log", "\n".join(log.splitlines()[-LOG_LINES:])),
        ("Diff", number_diff(diff)[0]),
    ]
    return "\n\n".join("## " + title + "\n" + body for title, body in parts)


def ask_llm(prompt):
    key = os.environ.get("LLM_API_KEY")
    model = os.environ.get("LLM_MODEL")
    if not key or not model:
        raise BadReport("Set LLM_API_KEY and LLM_MODEL in .env, then restart the workers.")
    url = (os.environ.get("LLM_BASE_URL") or "https://api.openai.com/v1") + "/chat/completions"
    body = {"model": model, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": prompt}]}
    request = urllib.request.Request(url, json.dumps(body).encode(),
                                     {"content-type": "application/json", "authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(request, timeout=90) as reply:
            return json.load(reply)["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as error:
        raise BadReport("The LLM answered with HTTP " + str(error.code) + ".")
    except OSError:
        raise BadReport("The LLM could not be reached.")


def check_report(answer, diff, sources):
    # sources are the log and traces as text. evidence that is not a whole line of one of them is thrown out.
    try:
        report = json.loads(answer)
        cause, file, line, evidence = report["cause"], report["file"], report["line"], report["evidence"]
    except (ValueError, KeyError, TypeError):
        raise BadReport("The answer was not the JSON we asked for.")
    if type(cause) is not str or not cause.strip() or type(file) is not str or type(evidence) is not list:
        raise BadReport("The answer was not the JSON we asked for.")
    if type(line) is not int or (file, line) not in number_diff(diff)[1]:
        raise BadReport("The answer blamed a line that is not in the diff.")
    real_lines = {row.strip() for text in sources for row in text.splitlines() if row.strip()}
    kept = [row.strip() for row in evidence if type(row) is str and row.strip() in real_lines]
    if not kept:
        raise BadReport("None of its evidence is in the log or traces.")
    return {"cause": cause.strip(), "file": file, "line": line, "evidence": list(dict.fromkeys(kept)),
            "rejected_lines": len(evidence) - len(kept)}
