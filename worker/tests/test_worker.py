import json
import subprocess

import pytest

import jobs
import make_local_aws
import worker
from cloud import BUCKET, TABLE, dynamo, s3, sqs
from simulate import HISTORY


def commit_called(message):
    p = subprocess.run(["git", "-C", HISTORY, "log", "--format=%H", "--grep", message], capture_output=True, text=True)
    return p.stdout.split()[-1]


def results(db, run_id):
    return db.execute("select test_id, status, finished_at from test_results where run_id = %s order by test_id",
                      (run_id,)).fetchall()


def run_status(db, run_id):
    return db.execute("select status from runs where id = %s", (run_id,)).fetchone()[0]


def events(run_id):
    reply = dynamo.query(TableName=TABLE, KeyConditionExpression="run_id = :r",
                         ExpressionAttributeValues={":r": {"S": str(run_id)}})
    return [(e["test_id"]["S"], e["status"]["S"]) for e in reply["Items"]]


def test_a_run_saves_results_files_and_events(database, new_run, queue_url):
    sha = commit_called("Tidy the divider")
    run_id = new_run(sha, 2)
    jobs.handle_job(database, {"run_id": run_id, "commit": sha, "test_id": "add"})
    assert run_status(database, run_id) == "running"
    jobs.handle_job(database, {"run_id": run_id, "commit": sha, "test_id": "div"})

    assert [r[:2] for r in results(database, run_id)] == [("add", "pass"), ("div", "fail")]
    assert run_status(database, run_id) == "grouping"
    assert events(run_id) == [("add", "running"), ("add", "pass"), ("div", "running"), ("div", "fail")]
    log = s3.get_object(Bucket=BUCKET, Key=f"runs/{run_id}/div.log")["Body"].read().decode()
    trace = s3.get_object(Bucket=BUCKET, Key=f"runs/{run_id}/div.trace")["Body"].read().decode()
    assert "ERROR" in log
    assert len(trace.splitlines()[0].split()) == 4


def test_the_same_job_twice_changes_nothing(database, new_run):
    sha = commit_called("Import")
    run_id = new_run(sha, 1)
    job = {"run_id": run_id, "commit": sha, "test_id": "add"}
    jobs.handle_job(database, job)
    first = results(database, run_id), events(run_id)
    jobs.handle_job(database, job)
    assert (results(database, run_id), events(run_id)) == first


def test_a_worker_that_dies_before_saving_the_row_is_recovered(database, new_run):
    sha = commit_called("Import")
    run_id = new_run(sha, 1)
    job = {"run_id": run_id, "commit": sha, "test_id": "add"}

    class DeadDatabase:
        def execute(self, sql, values):
            if sql.startswith("insert"):
                raise RuntimeError("worker died")
            return database.execute(sql, values)

    with pytest.raises(RuntimeError):
        jobs.handle_job(DeadDatabase(), job)
    assert results(database, run_id) == []
    jobs.handle_job(database, job)
    assert [r[:2] for r in results(database, run_id)] == [("add", "pass")]
    assert run_status(database, run_id) == "grouping"


def test_a_job_that_always_crashes_is_saved_as_an_error(database, new_run, queue_url):
    sha = commit_called("Import")
    run_id = new_run(sha, 1)
    sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps({"run_id": run_id, "commit": sha, "test_id": "nope"}))
    for _ in range(worker.MAX_TRIES):
        worker.work_once(database, queue_url, wait=3)
    assert [r[:2] for r in results(database, run_id)] == [("nope", "error")]
    worker.work_once(database, queue_url, wait=3)   # the grouping job
    assert run_status(database, run_id) == "done"
    assert "Messages" not in sqs.receive_message(QueueUrl=queue_url)


def test_local_setup_refuses_real_aws(monkeypatch):
    for url in ["", "https://sqs.us-east-1.amazonaws.com"]:
        monkeypatch.setenv("AWS_ENDPOINT_URL", url)
        with pytest.raises(SystemExit):
            make_local_aws.make_all()
