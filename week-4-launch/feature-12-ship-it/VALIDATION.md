# Week 4 — Validation evidence

**Recorded:** 2026-12-09  
**Branch:** `sheejith-dev`  
**Validated implementation:** [7908c1e](https://github.com/sheejithkv/aibootcamp/commit/7908c1e3fa05e2e15a9e3f1cde2d1fda6643b873)  
**Validated evaluation fixes:** [e407f7e](https://github.com/sheejithkv/aibootcamp/commit/e407f7e3cd88ef28abbbba3d9b43d2556c8045f7)

## Acceptance summary

| Check | Result | Evidence |
|---|---|---|
| F10 multimodal regression | PASS (mocked) | Voice fallback and vision API tests on both starter apps |
| F11 application startup and observability | PASS | Local Uvicorn startup, HTTP 200, JSON request logs |
| F11/F12 HTTP regression suite | PASS | 17/17 tests, 1.62 seconds |
| F11/F12 standalone live AI evaluation | PASS | 10/10 golden cases, threshold 70% |
| F12 image build and container deployment | PASS | Docker Compose build, running healthy container |
| F12 health endpoint and non-root execution | PASS | HTTP success, UID/GID 10001 |
| GitHub Actions | PASS | Run 48263125971: smoke and container jobs passed; live provider eval skipped in CI |
| Live multimodal acceptance | NOT RECORDED | No real STT, TTS or vision transaction evidence supplied |
| Existing application ChromaDB compatibility | OPEN | Standalone eval isolation is validated; original persisted collection is not repaired |

The local outputs below were supplied by the operator from WSL. GitHub workflow and job conclusions were independently checked through the GitHub API. Only relevant excerpts are retained; machine identifiers, home directory paths and credentials are omitted. A passing golden dataset does not establish general model accuracy or production readiness.

## 1. Source synchronization

Commands:

```bash
git pull --ff-only origin sheejith-dev
git log -1 --oneline
```

Observed output:

```text
7908c1e..e407f7e  sheejith-dev -> origin/sheejith-dev
Updating 7908c1e..e407f7e
Fast-forward
e407f7e (HEAD -> sheejith-dev, origin/sheejith-dev) Fix evaluation database isolation and provider rate-limit handling
```

## 2. Automated regression

Command from repository root:

```bash
python3 -m pytest week-4-launch/feature-12-ship-it/tests/test_smoke.py -v
```

Observed environment: Python 3.10.12, pytest 8.4.1, Linux (WSL).

Observed output (repository path prefix omitted from test identifiers):

```text
collected 17 items

test_health_ui_metrics_and_request_id[feature11] PASSED
test_health_ui_metrics_and_request_id[feature12] PASSED
test_chat_rate_limit_and_body[feature11] PASSED
test_chat_rate_limit_and_body[feature12] PASSED
test_structured_and_agent_transaction[feature11] PASSED
test_structured_and_agent_transaction[feature12] PASSED
test_eval_transaction_and_missing_file[feature11] PASSED
test_eval_transaction_and_missing_file[feature12] PASSED
test_multimodal_provider_fallback_and_vision[feature11] PASSED
test_multimodal_provider_fallback_and_vision[feature12] PASSED
test_eval_classifier_contract_and_isolated_retrieval PASSED
test_eval_runner_isolates_database PASSED
test_eval_request_pacing PASSED
test_eval_invalid_interval[-1] PASSED
test_eval_invalid_interval[nan] PASSED
test_eval_invalid_interval[inf] PASSED
test_eval_invalid_interval[invalid] PASSED

17 passed in 1.62s
```

These tests exercise HTTP endpoints with mocked provider operations, rate limits, request tracing, evaluation handling, and isolated storage/pacing logic. They do not establish live voice or vision provider availability.

## 3. Feature 11 application startup and request tracing

Command:

```bash
python3 -m uvicorn main:app \
  --app-dir week-4-launch/feature-11-production-design/starter \
  --host 127.0.0.1 --port 8000
```

Observed on 2026-12-09 at approximately 08:27 UTC, on implementation commit 7908c1e:

```text
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

HTTP 200 responses were observed for the UI, app.js, style.css, Swagger docs, OpenAPI schema, sessions, provider information, health and metrics endpoints. Example structured request log:

```json
{"timestamp":"2026-12-09T08:27:14.285880+00:00","level":"INFO","logger":"shared.middleware","message":"API request","request_id":"4c17f4d2-4423-42df-b63c-739f3f945c01","path":"/api/health","method":"GET","duration_ms":0.46,"status_code":200}
```

An incidental favicon.ico 404 was observed; it did not block the application startup or API checks.

## 4. Live evaluation and resolved execution blockers

The initial evaluation failed when ChromaDB 0.5.23 attempted to deserialize a persisted collection configuration:

```text
CollectionConfigurationInternal.from_json_str(json_str)
KeyError: '_type'
```

A fresh evaluation-only directory bypassed that failure. The next live run reached the configured Gemini-compatible endpoint but was rate limited:

```text
openai.RateLimitError: Error code: 429
RESOURCE_EXHAUSTED
Generate content requests per minute limit exceeded on Free Tier
Quota value: 15 requests/minute
Model: gemini-3.5-flash-lite
```

The exception came from the OpenAI-compatible client, with a Gemini quota error in the upstream response. The error does not establish that OpenAI was the upstream model provider.

Both mitigations were validated manually, then committed in e407f7e: temporary evaluation storage and a configurable six-second delay before each LLM call. The original database was not deleted or migrated.

Final validation command (no wrapper or temporary environment override):

```bash
python3 week-4-launch/feature-12-ship-it/tests/run_eval_ci.py
```

Observed output:

```text
[eval-ci] Running 10 eval cases (LLM delay: 6s) ...
[eval-ci] Results: 10/10 passed  (pass_rate=1.00)
  [PASS] gen-001
  [PASS] gen-002
  [PASS] gen-003
  [PASS] gen-004
  [PASS] gen-005
  [PASS] gen-006
  [PASS] dom-001
  [PASS] dom-002
  [PASS] dom-003
  [PASS] dom-004

[eval-ci] PASSED — pass rate 1.00 meets threshold 0.70
```

The 100% pass rate applies only to these ten golden cases. The isolated database does not contain the operator's application documents, and the domain cases check classification rather than answer correctness against actual internal runbooks.

## 5. Feature 12 Docker deployment

Commands from the Feature 12 directory:

```bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
curl -fsS http://127.0.0.1:8000/api/health
docker compose exec -T app id
```

Observed build output on 7908c1e (excerpts):

```text
[+] Building 76.5s (18/18) FINISHED
Image feature-12-ship-it-app           Built
Network feature-12-ship-it_default     Created
Volume feature-12-ship-it_chroma_data  Created
Volume feature-12-ship-it_uploads_data Created
Container feature-12-ship-it-app-1     Started
```

Subsequent local runtime checks:

```text
feature-12-ship-it-app-1   Up 15 minutes (healthy)   127.0.0.1:8000->8000/tcp
```

Health response:

```json
{"status":"ok","version":"12.0.0","provider":"openai","metrics":{"total_requests":35,"total_errors":0,"avg_latency_ms":0.61,"error_rate":0.0,"eval_last_run":null}}
```

Container identity:

```text
uid=10001(appuser) gid=10001(appuser) groups=10001(appuser)
```

This is evidence of local application liveness and non-root execution. The 35 requests and 0.61 ms average represent the observed API metric snapshot, not LLM response latency or a load test. The null evaluation field is consistent with the standalone evaluation running outside the web process; it does not prove a live HTTP evaluation transaction. The local image was built before the evaluation-runner-only follow-up commit; the latest commit was separately built and exercised by CI. Volume creation is proven, but restart/recreation data persistence has not been transaction-tested.

## 6. GitHub Actions evidence

Workflow: [Bootcamp F11-F12 validation — run 48263125971](https://github.com/sheejithkv/aibootcamp/actions/runs/48263125971)  
Associated push commit: e407f7e.

| Job | Conclusion | Verified step evidence |
|---|---|---|
| smoke | success | Dependency installation and pytest step succeeded |
| container | success | Image build and container startup, UI and non-root check succeeded |
| live-eval | success (skip path) | Actual live evaluation step skipped; GROQ_API_KEY not configured |

The workflow completed successfully. The live provider evidence comes from WSL, not GitHub Actions.

## 7. Closure and limitations

Week 4 core coding, automated regression, standalone live evaluation and local deployment checks are complete. Remaining acceptance/technical-debt items are live voice and vision, live HTTP evaluation, real document persistence and repair of the original application database configuration. Optional Feature 13 is outside Week 4 core scope. The application is a local bootcamp deployment, not an authenticated production service. No further core exercise code changes are established as necessary by the supplied evidence.
