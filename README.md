# ChipTriage

Helps chip engineers find why simulation tests failed after a design change.

**[Try the read-only demo](https://amacharla15.github.io/chiptriage/)**

Pick a commit of the [PicoRV32](https://github.com/YosysHQ/picorv32) processor. ChipTriage runs 45 instruction
tests on it, groups the failures that have the same cause, finds the commit that broke each group, and can ask an
LLM which line is to blame.

![A run filling in live](docs/run.png)

## What it does

1. **Runs the tests.** The API puts 45 jobs on a queue and workers simulate them. The page updates live.
2. **Groups the failures.** Each failing trace is compared with the last passing trace of that test. The first
   instruction that differs is the signature, for example `wrong value from lh`.
3. **Finds the first bad commit.** A binary search runs one test per group on older commits. Groups with the same
   first bad commit are merged.
4. **Tracks each group.** It has an owner and a status. It becomes fixed when all its tests pass on a newer commit,
   and reopens by itself if the signature comes back.
5. **Asks an agent.** The agent names a line and quotes evidence. Quotes that are not real lines of the log or the
   traces are thrown out. The engineer accepts or rejects the report.

![All runs](docs/runs.png)

![A failure group](docs/group.png)

## Run it

Needs Docker, Python 3, and Ubuntu or WSL (the setup script installs the simulator with apt).

```bash
bash sim/setup.sh
```

```bash
python3 scripts/make_history.py
```

```bash
docker compose up -d --build
```

| Page | Address |
|---|---|
| ChipTriage | http://localhost:8080 |
| Grafana dashboard | http://localhost:3001 |
| Jaeger traces | http://localhost:16686 |

To fill it with runs:

```bash
python3 scripts/run_history.py --every 3
```

For the agent, copy `.env.example` to `.env`, set the key and model, and run `docker compose up -d` again.
Everything else works without a key.

## How it is built

| Part | Job |
|---|---|
| `web/` | React pages, served by nginx |
| `api/` | Fastify REST API and the live event stream |
| `worker/` | Python workers: simulate, group, search commits, ask the agent |
| `sim/` | The simulator setup and the 45 tests |
| Postgres | Commits, runs, results, groups, owners, agent reports |
| SQS | Simulation, grouping and report jobs |
| DynamoDB | Live run events |
| S3 | Logs and traces |

Locally, [moto](https://github.com/getmoto/moto) stands in for SQS, DynamoDB and S3. Nothing touches real AWS.

A job can safely run twice. Files are overwritten, the first saved result wins, and the database row is written last,
so a worker that dies halfway leaves nothing half done.

One run is one OpenTelemetry trace, from the API request through every worker.

![Grafana dashboard](docs/grafana.png)

## Results

`scripts/make_history.py` builds a history of 40 commits. It hides 7 known bugs in 8 commits (one bug comes back near
the end), mixed with harmless edits. The answers are saved in `answers/`, which the app never sees.

Failing runs contain 33 bug and run pairs in total. For each one, did the app name the commit that added the bug?

| Order of the 40 runs | Right | Missed | Wrong commit blamed |
|---|---|---|---|
| Oldest first (the last pass is close, so this is easy) | 33 of 33 | 0 | 0 |
| Newest first (no earlier pass, so every search starts at the first commit) | 33 of 33 | 0 | 0 |

Each row is 1,800 test simulations, plus the ones the searches needed. A run took 1.3 seconds (median) and 4.5 seconds at worst, from the request until the
failures were grouped, with 4 workers on a 4-core machine.

To repeat a row, start from an empty app (`docker compose down -v`, then `up`). Add `--newest-first` for the second row.

```bash
python3 scripts/run_history.py --every 1
```

```bash
python3 scripts/score_groups.py
```

### The agent

`scripts/eval_agent.py` asks the agent about the 8 bad commits and scores the line it names. Results for
`gpt-6.1-terra`:

| What the agent saw | Right line |
|---|---|
| Everything: signature, traces, log and diff (4 times per commit) | 32 of 32 |
| Only the diff (once per commit) | 8 of 8 |
| Picking a changed line at random | 30% |

None of its 124 evidence lines were made up.

The second row matters: the agent finds these bugs from the diff alone. The commits change only 3 or 4 lines and the
bugs are easy to spot, so this eval does not show that the traces help. PicoRV32 is also public code that the model may
have seen in training. Harder commits are needed to tell.

## Limits

- The bugs are planted, one line each. Real bugs are messier.
- Two different bugs can have the same signature. In this history a second bug reopens the group of an earlier, already
  fixed `lh` bug. The page shows the earlier commit when that happens.
- If two bugs break the same test with the same signature in one run, only one commit is found.
- A test that also fails on the very first commit gets no group, because there is no passing trace to compare with.
- moto keeps logs in memory. Restarting it alone loses them while Postgres still lists the runs.
  `docker compose down -v` clears both.
- There is no login. Do not put it on the internet as it is.

## Demo site

`web/demo` holds the saved answers of 21 real runs. The demo is the same website reading those files, so it needs no
server and nobody can change anything. The live grid is replayed from the recorded events at a quarter of the real
speed. The agent is left out, because there is no server to
run it.

```bash
cd web && npm ci && npm run build:demo && npx vite preview --mode demo
```

Every push to `main` updates https://amacharla15.github.io/chiptriage/. In a fork, first choose "GitHub Actions" under
Settings, Pages, Source.

To save new runs, start from an empty app, run `python3 scripts/run_history.py --every 2`, then
`python3 scripts/save_demo.py`.

## Tests

The tests need the containers. The full flow test also needs the fake LLM and an empty app:

```bash
docker compose -f docker-compose.yml -f docker-compose.test.yml up -d --build
```

```bash
cd web && npm ci && npx playwright install chromium && npm test
```

```bash
cd api && npm ci && npm test
```

```bash
pip install -r worker/requirements.txt && pytest worker/tests
```

```bash
cd web && npm run test:demo
```

GitHub Actions runs all of these, checks the simulator, simulates every commit of the history, and checks that the app
finds the right commits. It does not run the agent eval, because that costs money.
