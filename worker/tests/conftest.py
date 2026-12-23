# These tests use the postgres and moto containers, with their own database, queue, table and bucket.
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SERVER = "postgres://chip:chip@localhost:5432/"

os.environ.update({
    "AWS_ENDPOINT_URL": "http://localhost:5001", "AWS_DEFAULT_REGION": "us-east-1",
    "AWS_ACCESS_KEY_ID": "local", "AWS_SECRET_ACCESS_KEY": "local",
    "JOBS_QUEUE": "worker-test-jobs", "EVENTS_TABLE": "worker-test-" + str(time.time()), "LOGS_BUCKET": "worker-test-logs"})
sys.path[:0] = [ROOT + "/worker", ROOT + "/worker/tests"]

import psycopg
import pytest

import make_local_aws
from cloud import QUEUE, sqs


@pytest.fixture(scope="session")
def database():
    schema = open(ROOT + "/db/schema.sql").read()
    with psycopg.connect(SERVER + "chiptriage", autocommit=True) as admin:
        admin.execute("drop database if exists worker_test with (force)")
        admin.execute("create database worker_test")
    make_local_aws.make_all()
    with psycopg.connect(SERVER + "worker_test", autocommit=True) as db:
        db.execute(schema)
        log = subprocess.run(["git", "-C", ROOT + "/data/history", "log", "--reverse", "--format=%H"],
                             check=True, capture_output=True, text=True).stdout.split()
        for position, sha in enumerate(log):
            db.execute("insert into commits values (%s, %s, 'message', 'Ana Costa', now())", (sha, position))
        yield db


@pytest.fixture
def queue_url():
    url = sqs.get_queue_url(QueueName=QUEUE)["QueueUrl"]
    sqs.purge_queue(QueueUrl=url)
    return url


@pytest.fixture
def new_run(database):
    def make(sha, total):
        return database.execute("insert into runs (commit_sha, total) values (%s, %s) returning id",
                                (sha, total)).fetchone()[0]
    return make
