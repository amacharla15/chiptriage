# Groups the failures of a finished run by signature, then by the commit that broke them.
from bisect_commits import first_bad
from cloud import BUCKET, s3
from groups import close_fixed_groups, save_group
from simulate import signature, simulate
from tracing import tracer


def read_trace(key):
    return s3.get_object(Bucket=BUCKET, Key=key)["Body"].read().decode().splitlines()


def last_pass(db, test, position, keep_job):
    # the newest older commit where this test passed: (sha, position, trace key)
    row = db.execute("select c.sha, c.position, t.trace_key from test_results t"
                     " join runs r on r.id = t.run_id join commits c on c.sha = r.commit_sha"
                     " where t.test_id = %s and t.status = 'pass' and c.position < %s"
                     " order by c.position desc, t.run_id desc limit 1", (test, position)).fetchone()
    if row or position == 0:
        return row
    # it was never run before this, so try the very first commit
    keep_job()
    sha = db.execute("select sha from commits where position = 0").fetchone()[0]
    status, log, trace = simulate(sha, test)
    if status != "pass":
        return None
    key = "first-commit/" + sha + "/" + test + ".trace"
    s3.put_object(Bucket=BUCKET, Key=key, Body=trace.encode())
    return sha, 0, key


def add_signatures(db, run_id, position, keep_job):
    # returns {signature: failures}. a test that never passed has nothing to compare with and gets no group.
    failures = {}
    rows = db.execute("select test_id, trace_key from test_results"
                      " where run_id = %s and status in ('fail', 'hang') order by test_id", (run_id,)).fetchall()
    for test, trace_key in rows:
        passed = last_pass(db, test, position, keep_job)
        if passed is None:
            continue
        sha, pass_position, pass_key = passed
        good = read_trace(pass_key)
        bad = read_trace(trace_key)
        name, line = signature(test, good, bad)
        db.execute("update test_results set signature = %s, diff_line = %s, pass_commit = %s, pass_trace_key = %s"
                   " where run_id = %s and test_id = %s", (name, line, sha, pass_key, run_id, test))
        failures.setdefault(name, []).append(
            {"test": test, "good": good, "pass_position": pass_position, "length": len(bad)})
    return failures


def find_first_bad(db, name, failures, position, keep_job):
    failure = min(failures, key=lambda f: f["length"])   # the shortest test is the fastest to repeat
    known = db.execute("select c.sha from failure_groups g join commits c on c.sha = g.first_bad_commit"
                       " where g.status <> 'fixed' and %s = any(g.signatures)"
                       " and c.position > %s and c.position <= %s limit 1",
                       (name, failure["pass_position"], position)).fetchone()
    if known:
        return known[0]

    def is_bad(sha):
        # another bug can break the same test, so only the same signature counts
        keep_job()
        status, log, trace = simulate(sha, failure["test"])
        return status != "pass" and signature(failure["test"], failure["good"], trace.splitlines())[0] == name

    rows = db.execute("select sha from commits where position between %s and %s order by position",
                      (failure["pass_position"], position)).fetchall()
    with tracer.start_as_current_span("find first bad commit", attributes={"signature": name, "commits": len(rows)}):
        return first_bad([row[0] for row in rows], is_bad)


def group_run(db, run_id, keep_job):
    with db.transaction():
        # one run at a time, so two runs cannot both make the same group
        db.execute("select pg_advisory_xact_lock(1)")
        status, sha, position = db.execute("select r.status, c.sha, c.position from runs r"
                                           " join commits c on c.sha = r.commit_sha where r.id = %s",
                                           (run_id,)).fetchone()
        # the status can still be "running" here, because the job is queued just before it changes
        if status in ("done", "error"):
            return
        by_commit = {}
        failures = add_signatures(db, run_id, position, keep_job)
        for name in failures:
            bad_commit = find_first_bad(db, name, failures[name], position, keep_job)
            by_commit.setdefault(bad_commit, []).append(name)
        for bad_commit, names in by_commit.items():
            save_group(db, run_id, position, bad_commit, names)
        close_fixed_groups(db, run_id, sha, position)
        db.execute("update runs set status = 'done', finished_at = now() where id = %s", (run_id,))
