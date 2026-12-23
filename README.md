# ChipTriage

Helps chip engineers find why simulation tests failed after a design change.
It runs 45 instruction tests on the PicoRV32 processor for any commit.

## Run it

Needs Docker, Python 3 and Ubuntu or WSL (the setup script installs the simulator with apt).

```bash
bash sim/setup.sh
```

```bash
python3 scripts/make_history.py
```

```bash
docker compose up -d --build
```

The API is on http://localhost:3000. Pick a commit from `GET /commits` and start a run:

```bash
curl -X POST localhost:3000/runs -H 'content-type: application/json' -d '{"commit":"428fc5e"}'
```

```bash
curl localhost:3000/runs
```

`docker compose down -v` deletes all runs. The local AWS stand-in (moto) keeps logs in memory,
so do not restart it alone: Postgres would remember runs whose logs are gone.

## Tests

The API and worker tests need the containers running.

```bash
cd api && npm ci && npm test
```

```bash
pip install -r worker/requirements.txt && pytest worker/tests
```

`python3 scripts/check_history.py` simulates every commit of the made-up history and checks
that only the planted bugs break tests.
