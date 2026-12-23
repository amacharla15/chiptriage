# Builds and runs simulations with sim/simlib.py.
import os
import subprocess
import sys

from tracing import tracer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM = os.environ.get("SIM_DIR", ROOT + "/sim")
HISTORY = os.environ.get("HISTORY_DIR", ROOT + "/data/history")
SCRATCH = os.environ.get("SCRATCH_DIR", "/tmp/chiptriage-sims")

sys.path.insert(0, SIM)
import simlib

os.chdir(SIM)   # simlib uses paths relative to sim/
os.makedirs(SCRATCH, exist_ok=True)


def git(*args):
    return subprocess.run(["git", "-c", "safe.directory=*", "-C", HISTORY] + list(args),
                          check=True, capture_output=True, text=True).stdout


def read_core(sha):
    return git("show", sha + ":picorv32.v")


def read_diff(sha):
    return git("show", "--format=", sha)


def get_sim(sha):
    # build once per commit. the rename means a half-built file is never used.
    sim = SCRATCH + "/" + sha
    if not os.path.exists(sim + ".vvp"):
        temp = sim + "_" + str(os.getpid())
        with tracer.start_as_current_span("build simulator"):
            simlib.build_sim(read_core(sha), temp)
        os.rename(temp + ".vvp", sim + ".vvp")
    return sim


def simulate(sha, test):
    # without its program the simulated chip just hangs, which would look like a design bug
    if test not in simlib.all_tests():
        raise ValueError("no such test: " + test)
    sim = get_sim(sha)
    with tracer.start_as_current_span("simulate", attributes={"test": test, "commit": sha}) as span:
        status, log, trace = simlib.run_test(sim, test)
        span.set_attribute("status", status)
    return status, log, "\n".join(trace) + "\n"


def signature(test, good, bad):
    # (what went wrong, first trace line that differs)
    return simlib.signature(test, good, bad)
