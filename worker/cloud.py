# AWS clients. AWS_ENDPOINT_URL points them at the local moto server.
import os

import boto3
from botocore.config import Config

QUEUE = os.environ.get("JOBS_QUEUE", "chiptriage-jobs")
TABLE = os.environ.get("EVENTS_TABLE", "chiptriage-events")
BUCKET = os.environ.get("LOGS_BUCKET", "chiptriage-logs")

sqs = boto3.client("sqs")
dynamo = boto3.client("dynamodb")
s3 = boto3.client("s3", config=Config(s3={"addressing_style": "path"}))
