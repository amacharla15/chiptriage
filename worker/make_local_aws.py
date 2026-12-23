# Makes the queue, table and bucket on the local moto server. It refuses to run against real AWS.
import os
from urllib.parse import urlparse

from cloud import BUCKET, QUEUE, TABLE, dynamo, s3, sqs


def make_all():
    host = urlparse(os.environ.get("AWS_ENDPOINT_URL", "")).hostname
    if host not in ("moto", "localhost", "127.0.0.1"):
        raise SystemExit("AWS_ENDPOINT_URL must point at a local moto server")
    sqs.create_queue(QueueName=QUEUE, Attributes={"VisibilityTimeout": "30"})
    if BUCKET not in [b["Name"] for b in s3.list_buckets()["Buckets"]]:
        s3.create_bucket(Bucket=BUCKET)
    if TABLE not in dynamo.list_tables()["TableNames"]:
        dynamo.create_table(
            TableName=TABLE,
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "run_id", "AttributeType": "S"},
                                  {"AttributeName": "event_id", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "run_id", "KeyType": "HASH"},
                       {"AttributeName": "event_id", "KeyType": "RANGE"}])


if __name__ == "__main__":
    make_all()
    print("local queue, table and bucket are ready")
