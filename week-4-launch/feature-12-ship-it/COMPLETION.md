# Features 11 and 12: SRE assistant completion

Run from the repository root (with your existing .env configured):

```sh
docker compose -f week-4-launch/feature-12-ship-it/docker-compose.yml config --quiet
docker compose -f week-4-launch/feature-12-ship-it/docker-compose.yml up --build
```

Open http://127.0.0.1:8000. Both the root and starter Compose entry points deploy the completed starter app. The image retains the repository layout to support the UI, MCP subprocesses and evaluation dataset. The health endpoint verifies liveness, not live LLM readiness.

Run the mocked HTTP regression suite: `python -m pytest week-4-launch/feature-12-ship-it/tests/test_smoke.py -v`.
Run the live eval (configured provider required): `python3 week-4-launch/feature-12-ship-it/tests/run_eval_ci.py`.
The standalone runner automatically uses a fresh temporary Chroma directory, leaving the application database unchanged. It waits six seconds before each classification and answer-generation call. Set `EVAL_REQUEST_INTERVAL_SECONDS` in the shell to change this delay (including `0` to disable pacing). Concurrent consumers of a shared provider quota may still cause HTTP 429 responses; the runner does not suppress provider errors. The existing application database compatibility issue is not repaired by this isolation.
The CI workflow is at `.github/workflows/bootcamp-f11-f12.yml`; a live eval is skipped when no Groq secret is configured. The 70% threshold checks golden cases, not full production correctness.

Scope and limitations: this remains a single-process bootcamp application, bound to loopback by default. There is no production authentication or durable session/document metadata store. Chroma's data directory is persisted, but in-memory records are not; the uploads volume is reserved by the exercise and the current upload handler does not persist raw files there. Do not expose this app to untrusted clients. A trusted provider configuration is required. Existing solution directories are left as instructional references. No cluster changes or remote tooling are needed for the tests.

## Validation evidence

See [Week 4 validation evidence](VALIDATION.md) for the WSL test outputs, deployment checks, GitHub Actions job results and outstanding limitations recorded on 2026-12-09.
