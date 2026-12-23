# Measures how often the agent names the right line, against the saved answers.
# Without --yes it only shows what it would ask. With --yes it calls the LLM, which costs money.
import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/worker")
import agent
from simulate import read_diff, signature, simlib, simulate


def make_case(args):
    # finds a test this bug broke, by running the bad commit and the one before it
    planted, before = args
    best = None
    for test in simlib.all_tests():
        status, log, bad = simulate(planted["sha"], test)
        if status == "pass":
            continue
        good_status, good_log, good = simulate(before, test)
        if good_status == "pass" and (best is None or len(bad) < len(best["bad"])):
            best = {"test": test, "log": log, "good": good, "bad": bad}
    name, line = signature(best["test"], best["good"].splitlines(), best["bad"].splitlines())
    diff = read_diff(planted["sha"])
    prompt = agent.build_prompt(name, line, best["good"].splitlines(), best["bad"].splitlines(), best["log"], diff)
    return dict(best, planted=planted, diff=diff, prompt=prompt)


def ask(case):
    # returns (right line, evidence kept, evidence rejected, what it said)
    right = (case["planted"]["file"], case["planted"]["line"])
    try:
        report = agent.check_report(agent.ask_llm(case["prompt"]), case["diff"], [case["good"], case["bad"], case["log"]])
    except agent.BadReport as problem:
        return False, 0, 0, str(problem)
    said = (report["file"], report["line"])
    return said == right, len(report["evidence"]), report["rejected_lines"], "line " + str(report["line"])


def ask_diff_only(case):
    # the same question without the signature, traces and log, to see if they help at all
    right = (case["planted"]["file"], case["planted"]["line"])
    try:
        report = json.loads(agent.ask_llm("## Diff\n" + agent.number_diff(case["diff"])[0]))
        said = (report.get("file"), report.get("line"))
    except (agent.BadReport, ValueError, AttributeError) as problem:
        return False, 0, 0, str(problem)
    return said == right, 0, 0, "line " + str(said[1])


def load_env():
    if os.path.exists(ROOT + "/.env"):
        for row in open(ROOT + "/.env"):
            name, equals, value = row.strip().partition("=")
            if equals and not name.startswith("#"):
                os.environ.setdefault(name, value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="really call the LLM")
    parser.add_argument("--repeat", type=int, default=1, help="times to ask about each bug")
    parser.add_argument("--diff-only", action="store_true", help="hide the signature, traces and log")
    options = parser.parse_args()
    load_env()

    answers = json.load(open(ROOT + "/answers/history.json"))
    order = [c["sha"] for c in answers["commits"]]
    jobs = [(p, order[order.index(p["sha"]) - 1]) for p in answers["planted"]]
    with ProcessPoolExecutor() as pool:
        cases = list(pool.map(make_case, jobs))

    guess = 0
    for case in cases:
        added = sum(row.startswith("+") and not row.startswith("+++") for row in case["diff"].splitlines())
        guess += 1 / added / len(cases)
        print(case["planted"]["bug"], "test", case["test"], "-", added, "changed lines,", len(case["prompt"]), "characters")
    print(f"picking a changed line at random would be right {guess:.0%} of the time")
    print(len(cases) * options.repeat, "questions,", sum(len(c["prompt"]) for c in cases) * options.repeat, "characters in total")
    if not options.yes:
        print("nothing was sent. add --yes to call the LLM.")
        return

    right = kept = rejected = 0
    questions = [case for case in cases for _ in range(options.repeat)]
    with ThreadPoolExecutor(4) as pool:
        replies = pool.map(ask_diff_only if options.diff_only else ask, questions)
        for case, (ok, good_lines, bad_lines, said) in zip(questions, replies):
            right += ok
            kept += good_lines
            rejected += bad_lines
            print("RIGHT" if ok else "WRONG", case["planted"]["bug"], "-", said, "- answer is line", case["planted"]["line"])
    total = len(questions)
    print(f"{os.environ.get('LLM_MODEL')}: right line {right} of {total} ({right / total:.0%})")
    if not options.diff_only:
        print(rejected, "of", kept + rejected, "evidence lines were made up")


if __name__ == "__main__":
    main()
