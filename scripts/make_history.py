# Makes data/history, a git repo of the processor with about 40 commits, some with bugs.
# The answers go to answers/history.json. The app and the agent never read that file.
import json
import os
import shutil
import subprocess

from history_plan import STEPS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM = ROOT + "/sim"
REPO = ROOT + "/data/history"
AUTHORS = ["Ana Costa", "Ben Okafor", "Chen Wei"]

# git reads these instead of the user's own settings, so the commit ids come out the same everywhere
CLEAN_GIT = {"PATH": os.environ["PATH"], "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1"}


def git(args, env=CLEAN_GIT):
    p = subprocess.run(["git", "-C", REPO] + args, env=env, check=True, capture_output=True, text=True)
    return p.stdout.strip()


def commit(number, message):
    # commits land on weekdays at 10:00, starting on Monday 3 November 2025
    day = number // 5 * 7 + number % 5
    date = str(1762164000 + day * 86400) + " +0000"
    name = AUTHORS[number % len(AUTHORS)]
    email = name.split()[0].lower() + "@example.com"
    env = dict(CLEAN_GIT)
    for who in ["AUTHOR", "COMMITTER"]:
        env["GIT_" + who + "_NAME"] = name
        env["GIT_" + who + "_EMAIL"] = email
        env["GIT_" + who + "_DATE"] = date
    git(["add", "-A"], env)
    git(["commit", "-q", "-m", message], env)
    return git(["rev-parse", "HEAD"])


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def with_line_above(text, old):
    # a bug's text alone can match another line (beq and bne look alike), so include the line above it
    assert text.count(old) == 1, old
    end = text.index(old) + len(old)
    start = text.rindex("\n", 0, text.rindex("\n", 0, end)) + 1
    return text[start:end]


def main():
    bugs = {b["name"]: b for b in json.load(open(SIM + "/bugs.json"))}
    shutil.rmtree(REPO, ignore_errors=True)
    os.makedirs(REPO)
    git(["init", "-q", "-b", "main"])
    shutil.copy(SIM + "/picorv32/COPYING", REPO)
    text = open(SIM + "/picorv32/picorv32.v").read()

    open(REPO + "/picorv32.v", "w").write(text)
    commits = [{"sha": commit(0, "Import the PicoRV32 core"), "active": []}]
    planted = []
    active = []
    swaps = {}

    for number, (message, add, remove, edits) in enumerate(STEPS, start=1):
        for old, new in edits:
            text = replace_once(text, old, new)
        if add:
            good = with_line_above(text, bugs[add]["old"])
            bad = good.replace(bugs[add]["old"], bugs[add]["new"])
            text = replace_once(text, good, bad)
            swaps[add] = (good, bad)
            active.append(add)
        if remove:
            good, bad = swaps[remove]
            text = replace_once(text, bad, good)
            active.remove(remove)
        open(REPO + "/picorv32.v", "w").write(text)
        sha = commit(number, message)
        commits.append({"sha": sha, "active": list(active)})
        if add:
            line = text[:text.index(bad)].count("\n") + 2
            planted.append({"bug": add, "sha": sha, "file": "picorv32.v", "line": line,
                            "code": bugs[add]["new"], "fixed_in": None})
        if remove:
            for p in planted:
                if p["bug"] == remove:
                    p["fixed_in"] = sha

    os.makedirs(ROOT + "/answers", exist_ok=True)
    json.dump({"planted": planted, "commits": commits}, open(ROOT + "/answers/history.json", "w"), indent=2)
    print("made", len(commits), "commits in data/history with", len(planted), "planted bugs")


main()
