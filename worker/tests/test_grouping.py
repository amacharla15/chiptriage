import pytest

import jobs
from bisect_commits import first_bad
from grouping import group_run


@pytest.fixture
def run_commit(database, new_run, queue_url):
    # runs a few tests on the commit at this position and groups the failures
    def run(position, tests):
        sha = database.execute("select sha from commits where position = %s", (position,)).fetchone()[0]
        run_id = new_run(sha, len(tests))
        for test in tests:
            jobs.handle_job(database, {"run_id": run_id, "commit": sha, "test_id": test})
        jobs.handle_job(database, {"kind": "group", "run_id": run_id})
        return run_id
    return run


@pytest.fixture(autouse=True)
def empty_database(database):
    database.execute("truncate runs, test_results, failure_groups, agent_reports cascade")


def groups(db):
    rows = db.execute("select g.status, c.position, g.signatures from failure_groups g"
                      " join commits c on c.sha = g.first_bad_commit order by g.id").fetchall()
    return [tuple(row) for row in rows]


def test_first_bad_finds_every_position():
    commits = list(range(20))
    for bad in range(1, 20):
        assert first_bad(commits, lambda c: c >= bad) == bad


def test_first_bad_tries_few_commits():
    tried = []
    first_bad(list(range(1024)), lambda c: tried.append(c) or c >= 700)
    assert len(tried) == 10


def test_groups_with_the_same_bad_commit_are_merged(database, run_commit):
    run_commit(12, ["blt", "slt"])
    run_commit(18, ["blt", "slt"])
    assert groups(database) == [("open", 14, ["wrong jump from blt", "wrong value from slt"])]


def test_works_without_any_earlier_run(database, run_commit):
    run_commit(28, ["div", "lhu", "add"])
    assert groups(database) == [("open", 27, ["wrong value from div"]), ("open", 25, ["wrong value from lhu"])]


def test_another_bug_that_breaks_the_same_test_is_not_blamed(database, run_commit):
    # commits 21 and 22 break almost every test, lhu included
    run_commit(20, ["lhu"])
    run_commit(26, ["lhu"])
    assert groups(database) == [("open", 25, ["wrong value from lhu"])]


def test_a_group_is_fixed_and_then_reopened(database, run_commit):
    run_commit(3, ["sra", "srai"])
    assert [g[0] for g in groups(database)] == ["open"]
    run_commit(8, ["sra", "srai"])
    assert [g[0] for g in groups(database)] == ["fixed"]
    run_commit(5, ["sra", "srai"])      # an old commit fails, which says nothing about the fix
    assert [g[0] for g in groups(database)] == ["fixed"]
    run_commit(37, ["sra", "srai"])
    assert groups(database) == [("reopened", 36, ["wrong value from sra", "wrong value from srai"])]


def test_a_group_stays_open_until_all_its_tests_pass(database, run_commit):
    run_commit(3, ["sra", "srai"])
    run_commit(8, ["sra"])
    assert [g[0] for g in groups(database)] == ["open"]


def test_grouping_twice_changes_nothing(database, run_commit):
    run_id = run_commit(3, ["sra"])
    before = database.execute("select * from failure_groups, runs, test_results").fetchall()
    group_run(database, run_id, lambda: None)
    assert database.execute("select * from failure_groups, runs, test_results").fetchall() == before


def test_grouping_works_if_the_job_arrives_before_the_status_changes(database, new_run):
    sha = database.execute("select sha from commits where position = 3").fetchone()[0]
    run_id = new_run(sha, 1)
    jobs.save_result(database, run_id, "sra", "pass", 0, "", "")
    group_run(database, run_id, lambda: None)
    assert database.execute("select status from runs").fetchone()[0] == "done"
