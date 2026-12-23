# Runs one simulation job. Doing the same job twice is safe: files are overwritten and the
# first saved result wins.
import json
import time
from datetime import datetime, timezone

from cloud import BUCKET, QUEUE, TABLE, dynamo, s3, sqs
from grouping import group_run
from reports import write_report
from tracing import add_trace
from simulate import simulate


def write_event(run_id, test, status):
    now = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    dynamo.put_item(TableName=TABLE, Item={
        "run_id": {"S": str(run_id)},
        "event_id": {"S": now + "#" + test},
        "test_id": {"S": test},
        "status": {"S": status}})


def save_result(db, run_id, test, status, seconds, log, trace):
    folder = "runs/" + str(run_id) + "/" + test
    s3.put_object(Bucket=BUCKET, Key=folder + ".log", Body=log.encode())
    s3.put_object(Bucket=BUCKET, Key=folder + ".trace", Body=trace.encode())
    write_event(run_id, test, status)
    # the database row goes last, so a job that has a row has everything
    db.execute("insert into test_results (run_id, test_id, status, seconds, log_key, trace_key)"
               " values (%s, %s, %s, %s, %s, %s) on conflict do nothing",
               (run_id, test, status, seconds, folder + ".log", folder + ".trace"))


def finish_run(db, run_id):
    # when the last test is in, queue the job that groups the failures
    ready = db.execute("select 1 from runs where id = %s and status = 'running'"
                       " and total = (select count(*) from test_results where run_id = %s)",
                       (run_id, run_id)).fetchone()
    if ready:
        url = sqs.get_queue_url(QueueName=QUEUE)["QueueUrl"]
        sqs.send_message(QueueUrl=url, MessageBody=json.dumps(add_trace({"kind": "group", "run_id": run_id})))
        db.execute("update runs set status = 'grouping' where id = %s and status = 'running'", (run_id,))


def handle_job(db, job, keep_job=lambda seconds=30: None):
    # keep_job asks SQS for more time, for jobs that can be slow
    if job.get("kind") == "group":
        group_run(db, job["run_id"], keep_job)
    elif job.get("kind") == "report":
        write_report(db, job["report_id"], keep_job)
    else:
        handle_test(db, job)


def handle_test(db, job):
    run_id, test = job["run_id"], job["test_id"]
    done = db.execute("select 1 from test_results where run_id = %s and test_id = %s", (run_id, test)).fetchone()
    if not done:
        write_event(run_id, test, "running")
        start = time.monotonic()
        status, log, trace = simulate(job["commit"], test)
        save_result(db, run_id, test, status, time.monotonic() - start, log, trace)
    finish_run(db, run_id)


def give_up(db, job, reason):
    if job.get("kind") == "group":
        db.execute("update runs set status = 'error', finished_at = now() where id = %s", (job["run_id"],))
        return
    if job.get("kind") == "report":
        db.execute("update agent_reports set status = 'failed', error = 'The worker crashed.' where id = %s",
                   (job["report_id"],))
        return
    save_result(db, job["run_id"], job["test_id"], "error", 0, reason, "")
    finish_run(db, job["run_id"])
