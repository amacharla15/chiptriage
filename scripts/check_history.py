# Runs all 45 tests on every commit in data/history and checks that only the planted bugs break anything.
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/sim")
import simlib

# how many tests each bug breaks on its own, from sim/try_bugs.py
BREAKS = {"sra_zero_fill": 3, "lh_zero_extend": 3, "lb_zero_extend": 2, "lt_unsigned": 4,
          "bne_as_beq": 44, "halfword_high": 4, "div_sign": 1}


def run_commit(args):
    folder, sha = args
    core = subprocess.run(["git", "-C", ROOT + "/data/history", "show", sha + ":picorv32.v"],
                          check=True, capture_output=True, text=True).stdout
    sim = folder + "/" + sha
    simlib.build_sim(core, sim)
    return {t: simlib.run_test(sim, t) for t in simlib.all_tests()}


def main():
    os.chdir(ROOT + "/sim")
    commits = json.load(open(ROOT + "/answers/history.json"))["commits"]
    problems = 0
    with tempfile.TemporaryDirectory() as folder, ProcessPoolExecutor() as pool:
        results = pool.map(run_commit, [(folder, c["sha"]) for c in commits])
        first = None
        for number, (c, result) in enumerate(zip(commits, results)):
            first = first or result
            failed = [t for t in result if result[t][0] != "pass"]
            changed = [t for t in result if result[t][0] == "pass" and result[t][2] != first[t][2]]
            expected = sum(BREAKS[b] for b in c["active"])
            ok = len(failed) == expected and (changed == [] or c["active"] != [])
            problems += not ok
            print(number, c["sha"][:7], len(failed), "failed", "ok" if ok else "WRONG", " ".join(c["active"]), changed)
    print("problems:", problems)
    raise SystemExit(problems > 0)


main()
