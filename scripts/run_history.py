# Runs a set of commits through the app, oldest first. Example: python3 scripts/run_history.py --every 3
import argparse
import json
import time
import urllib.request

API = "http://localhost:3000"


def call(path, body=None):
    data = json.dumps(body).encode() if body else None
    request = urllib.request.Request(API + path, data, {"content-type": "application/json"} if body else {})
    return json.load(urllib.request.urlopen(request))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--every", type=int, default=3)
    step = parser.parse_args().every
    commits = sorted(call("/commits"), key=lambda c: c["position"])
    chosen = commits[::step]
    if chosen[-1] != commits[-1]:
        chosen.append(commits[-1])
    for commit in chosen:
        run = call("/runs", {"commit": commit["sha"]})
        while run["status"] in ("running", "grouping"):
            time.sleep(0.3)
            run = call("/runs/" + str(run["id"]))
        print("run", run["id"], "commit", commit["position"], commit["sha"][:7], run["status"], run["failed"], "failed")
        for g in run["groups"]:
            print("    group", g["id"], g["status"], g["first_bad_commit"][:7], ", ".join(g["signatures"]))


if __name__ == "__main__":
    main()
