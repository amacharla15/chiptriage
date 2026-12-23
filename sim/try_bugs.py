# Plants each bug from bugs.json, runs all tests, and groups the failures by signature.
import json
import simlib

core = open("picorv32/picorv32.v").read()
tests = simlib.all_tests()

simlib.build_sim(core, "build/good")
good = {}
for t in tests:
    status, log, trace = simlib.run_test("build/good", t)
    if status != "pass":
        print("clean design failed", t)
        raise SystemExit(1)
    good[t] = trace
print("clean design:", len(tests), "tests pass")

total_failures = 0
total_groups = 0
bugs = json.load(open("bugs.json"))
for bug in bugs:
    assert core.count(bug["old"]) == 1
    simlib.build_sim(core.replace(bug["old"], bug["new"]), "build/bad")
    groups = {}
    failures = 0
    for t in tests:
        status, log, trace = simlib.run_test("build/bad", t)
        if status == "pass":
            continue
        failures += 1
        sig, line = simlib.signature(t, good[t], trace)
        if sig not in groups:
            groups[sig] = []
        groups[sig].append(t)
    print()
    print(bug["name"], "-", failures, "failed tests")
    for sig in groups:
        print("   ", sig, "-", len(groups[sig]), "tests:", " ".join(groups[sig][:6]))
    total_failures += failures
    total_groups += len(groups)
print()
print(len(bugs), "bugs,", total_failures, "failed tests,", total_groups, "groups")
