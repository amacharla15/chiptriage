# Compares the first bad commits the app found with the saved answers. Only for checking, the app never does this.
import json
import os

from run_history import call

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    answers = json.load(open(ROOT + "/answers/history.json"))
    positions = {c["sha"]: i for i, c in enumerate(answers["commits"])}
    right = missed = wrong = 0
    for run in sorted(call("/runs"), key=lambda r: r["id"]):
        here = positions[run["commit_sha"]]
        expected = set()
        for p in answers["planted"]:
            fixed = positions[p["fixed_in"]] if p["fixed_in"] else len(positions)
            if positions[p["sha"]] <= here < fixed:
                expected.add(p["sha"])
        found = {g["first_bad_commit"] for g in call("/runs/" + str(run["id"]))["groups"]}
        right += len(expected & found)
        missed += len(expected - found)
        wrong += len(found - expected)
    print("first bad commits:", right, "right,", missed, "missed,", wrong, "wrong")


main()
