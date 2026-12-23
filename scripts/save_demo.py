# Saves the answers of a running app to web/demo, for the read-only demo site.
import json
import os
import shutil
import urllib.request

from run_history import API, call

FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/web/demo/"


def read(path):
    return urllib.request.urlopen(API + path).read().decode()


def save(name, text):
    os.makedirs(os.path.dirname(FOLDER + name), exist_ok=True)
    with open(FOLDER + name, "w") as f:
        f.write(text)


def save_json(name, data):
    save(name + ".json", json.dumps(data) + "\n")


def save_run(run_id):
    path = "/runs/" + str(run_id)
    run = call(path)
    save_json(path[1:], run)
    lines = [line[6:] for line in read(path + "/events").splitlines() if line.startswith("data: {\"")]
    save_json(path[1:] + "/events", [json.loads(line) for line in lines])
    for result in run["results"]:
        if result["status"] != "pass":
            save(path[1:] + "/" + result["test_id"] + ".log.txt", read(path + "/tests/" + result["test_id"] + "/log"))
    return [group["id"] for group in run["groups"]]


def save_group(group_id):
    path = "/groups/" + str(group_id)
    group = call(path)
    group["report"] = None
    save_json(path[1:], group)
    newest = max(f["run_id"] for f in group["failures"])
    for f in group["failures"]:
        if f["run_id"] == newest:   # the page only compares traces of the newest run
            lines = call(path + "/compare?run=" + str(newest) + "&test=" + f["test_id"])
            save_json(path[1:] + "/compare/" + str(newest) + "-" + f["test_id"], lines)


def main():
    shutil.rmtree(FOLDER, ignore_errors=True)
    runs = call("/runs")
    assert all(run["status"] == "done" for run in runs)
    save_json("runs", runs)
    save_json("commits", call("/commits"))
    save_json("owners", call("/owners"))
    groups = set()
    for run in runs:
        groups.update(save_run(run["id"]))
    for group_id in groups:
        save_group(group_id)
    print("saved", len(runs), "runs and", len(groups), "groups to web/demo")


main()
