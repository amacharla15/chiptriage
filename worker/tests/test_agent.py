import json

import pytest

import agent
import fake_llm
import jobs

GOOD = ["00000000 00018137 x2 00018000", "00000004 0220c1b3 x3 fffffffd"]
BAD = ["00000000 00018137 x2 00018000", "00000004 0220c1b3 x3 00000003"]
LOG = "div..ERROR\nAD\n"
DIFF = """diff --git a/a.v b/a.v
--- a/a.v
+++ b/a.v
@@ -10,3 +10,3 @@ module a
 same
-old
+new
 same
"""
SOURCES = ["\n".join(GOOD), "\n".join(BAD), LOG]


def answer(**changes):
    return json.dumps({"cause": "sign lost", "file": "a.v", "line": 11, "evidence": [BAD[1]], **changes})


def test_diff_lines_get_new_file_numbers():
    text, places = agent.number_diff(DIFF)
    assert "   11 +new" in text
    assert places == {("a.v", 10), ("a.v", 11), ("a.v", 12)}


def test_the_prompt_has_everything_the_agent_needs():
    prompt = agent.build_prompt("wrong value from div", 1, GOOD, BAD, LOG, DIFF)
    for text in ["wrong value from div", GOOD[1], BAD[1], "div..ERROR", "11 +new"]:
        assert text in prompt


def test_made_up_evidence_is_thrown_out():
    fake = ["00000004 0220c1b3 x3 00000009", "0220c1b3", "", 7, "ERROR"]
    report = agent.check_report(answer(evidence=[BAD[1], "  AD "] + fake), DIFF, SOURCES)
    assert report["evidence"] == [BAD[1], "AD"]
    assert report["rejected_lines"] == len(fake)


@pytest.mark.parametrize("bad", [
    "not json", "[]", "null", "{}", answer(evidence=["made up"]), answer(evidence=[]), answer(evidence="AD"),
    answer(line=99), answer(line="11"), answer(line=[11]), answer(file="b.v"), answer(file=["a.v"]), answer(cause=""), answer(cause=None)])
def test_bad_answers_are_refused(bad):
    with pytest.raises(agent.BadReport):
        agent.check_report(bad, DIFF, SOURCES)


def test_no_key_means_no_call(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    with pytest.raises(agent.BadReport, match="LLM_API_KEY"):
        agent.ask_llm("hello")


@pytest.fixture
def pending_report(database, new_run, queue_url):
    sha = database.execute("select sha from commits where position = 27").fetchone()[0]
    run_id = new_run(sha, 1)
    jobs.handle_job(database, {"run_id": run_id, "commit": sha, "test_id": "div"})
    jobs.handle_job(database, {"kind": "group", "run_id": run_id})
    return database.execute("insert into agent_reports (group_id, commit_sha) select group_id, first_bad_commit"
                            " from test_results where run_id = %s returning id", (run_id,)).fetchone()[0]


def test_a_report_is_saved_once(database, pending_report, monkeypatch):
    questions = []
    monkeypatch.setattr(agent, "ask_llm", lambda prompt: questions.append(prompt) or json.dumps(fake_llm.answer(prompt)))
    for _ in range(2):
        jobs.handle_job(database, {"kind": "report", "report_id": pending_report})
    status, file, evidence, rejected = database.execute(
        "select status, file, evidence, rejected_lines from agent_reports where id = %s", (pending_report,)).fetchone()
    assert (status, file, len(evidence), rejected) == ("ready", "picorv32.v", 1, 1)
    assert len(questions) == 1


def test_a_failed_report_says_why(database, pending_report, monkeypatch):
    monkeypatch.setattr(agent, "ask_llm", lambda prompt: "sorry")
    jobs.handle_job(database, {"kind": "report", "report_id": pending_report})
    row = database.execute("select status, error from agent_reports where id = %s", (pending_report,)).fetchone()
    assert tuple(row) == ("failed", "The answer was not the JSON we asked for.")
