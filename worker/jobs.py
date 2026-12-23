# Runs one simulation job. Doing the same job twice is safe: files are overwritten and the
# first saved result wins.
import time
from datetime import datetime, timezone

from cloud import BUCKET, TABLE, dynamo, s3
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
    db.execute("update runs set status = 'done', finished_at = now()"
               " where id = %s and status = 'running'"
               " and total = (select count(*) from test_results where run_id = %s)", (run_id, run_id))


def handle_job(db, job):
    run_id, test = job["run_id"], job["test_id"]
    done = db.execute("select 1 from test_results where run_id = %s and test_id = %s", (run_id, test)).fetchone()
    if not done:
        write_event(run_id, test, "running")
        start = time.monotonic()
        status, log, trace = simulate(job["commit"], test)
        save_result(db, run_id, test, status, time.monotonic() - start, log, trace)
    finish_run(db, run_id)


def give_up(db, job, reason):
    save_result(db, job["run_id"], job["test_id"], "error", 0, reason, "")
    finish_run(db, job["run_id"])
