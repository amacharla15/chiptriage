# A stand-in LLM for tests. It blames the first added line and mixes one made-up line into its evidence.
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer


def answer(prompt):
    failing = prompt.split("## First different line, failing trace\n")[1].splitlines()[0]
    file = re.search(r"^file (.+)$", prompt, re.M).group(1)
    line = int(re.search(r"^ *(\d+) \+", prompt, re.M).group(1))
    return {"cause": "Fake report for tests.", "file": file, "line": line,
            "evidence": [failing, "deadbeef deadbeef x9 deadbeef"]}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        content = json.dumps(answer(body["messages"][1]["content"]))
        reply = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
        self.send_response(200)
        self.send_header("content-length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)


if __name__ == "__main__":
    HTTPServer(("", 9000), Handler).serve_forever()
