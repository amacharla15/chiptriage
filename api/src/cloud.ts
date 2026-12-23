import { GetObjectCommand, NoSuchKey, S3Client } from "@aws-sdk/client-s3";
import { GetQueueUrlCommand, SendMessageBatchCommand, SQSClient } from "@aws-sdk/client-sqs";
import { config } from "./config.js";
import { addTrace } from "./tracing.js";

// the clients read AWS_ENDPOINT_URL, which points at the local moto server
const sqs = new SQSClient({});
const s3 = new S3Client({ forcePathStyle: true });

export type Job = { run_id: number; commit: string; test_id: string } | { kind: "report"; report_id: number };

export async function sendJobs(jobs: Job[]) {
  const { QueueUrl } = await sqs.send(new GetQueueUrlCommand({ QueueName: config.queue }));
  // SQS takes at most 10 messages at a time
  for (let i = 0; i < jobs.length; i += 10) {
    const entries = jobs.slice(i, i + 10).map((job, n) => ({ Id: String(n), MessageBody: JSON.stringify(addTrace(job)) }));
    const reply = await sqs.send(new SendMessageBatchCommand({ QueueUrl, Entries: entries }));
    if (reply.Failed?.length) throw new Error("SQS refused " + reply.Failed.length + " jobs");
  }
}

export async function readFile(key: string) {
  try {
    const reply = await s3.send(new GetObjectCommand({ Bucket: config.bucket, Key: key }));
    return await reply.Body!.transformToString();
  } catch (error) {
    if (error instanceof NoSuchKey) return null;
    throw error;
  }
}
