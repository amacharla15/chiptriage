# Takes jobs from SQS until it is told to stop.
import json
import os
import signal
import traceback

import psycopg

from cloud import QUEUE, sqs
from jobs import give_up, handle_job

MAX_TRIES = 3
running = True


def stop(signum, frame):
    global running
    running = False


def work_once(db, queue_url, wait=5):
    reply = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=1, WaitTimeSeconds=wait,
                                AttributeNames=["ApproximateReceiveCount"])
    for message in reply.get("Messages", []):
        job = json.loads(message["Body"])
        receipt = message["ReceiptHandle"]

        def set_timeout(seconds):
            sqs.change_message_visibility(QueueUrl=queue_url, ReceiptHandle=receipt, VisibilityTimeout=seconds)

        try:
            handle_job(db, job, keep_job=lambda: set_timeout(30))
        except psycopg.OperationalError:
            raise   # lost the database, so let the container restart. SQS gives the job to someone else.
        except Exception:
            traceback.print_exc()
            if int(message["Attributes"]["ApproximateReceiveCount"]) < MAX_TRIES:
                set_timeout(1)
                continue
            give_up(db, job, traceback.format_exc())
        sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=receipt)
        print("finished", message["Body"], flush=True)


def main():
    signal.signal(signal.SIGTERM, stop)
    queue_url = sqs.get_queue_url(QueueName=QUEUE)["QueueUrl"]
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        print("worker ready", flush=True)
        while running:
            work_once(db, queue_url)


if __name__ == "__main__":
    main()
