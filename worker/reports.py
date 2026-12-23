# Writes an agent report for a failure group.
import json

import agent
from cloud import BUCKET, s3
from simulate import read_diff
from tracing import tracer


def read_text(key):
    return s3.get_object(Bucket=BUCKET, Key=key)["Body"].read().decode()


def make_report(db, group_id, commit):
    # the newest failure of this group.
    row = db.execute("select signature, diff_line, pass_trace_key, trace_key, log_key from test_results"
                     " where group_id = %s and first_bad_commit = %s order by run_id desc, test_id limit 1",
                     (group_id, commit)).fetchone()
    signature, diff_line, *keys = row
    good, bad, log = [read_text(key) for key in keys]
    diff = read_diff(commit)
    prompt = agent.build_prompt(signature, diff_line, good.splitlines(), bad.splitlines(), log, diff)
    with tracer.start_as_current_span("ask llm"):
        answer = agent.ask_llm(prompt)
    return agent.check_report(answer, diff, [good, bad, log])


def write_report(db, report_id, keep_job):
    row = db.execute("select group_id, commit_sha from agent_reports where id = %s and status = 'pending'",
                     (report_id,)).fetchone()
    if row is None:
        return   # this job already ran
    keep_job(120)   # longer than the LLM timeout, so nobody pays for the same question twice
    try:
        report = make_report(db, *row)
    except agent.BadReport as problem:
        db.execute("update agent_reports set status = 'failed', error = %s where id = %s", (str(problem), report_id))
        return
    db.execute("update agent_reports set status = 'ready', cause = %s, file = %s, line = %s, evidence = %s,"
               " rejected_lines = %s where id = %s",
               (report["cause"], report["file"], report["line"], json.dumps(report["evidence"]),
                report["rejected_lines"], report_id))
