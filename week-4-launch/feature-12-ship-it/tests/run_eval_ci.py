"""
CI eval quality gate for Feature 12: Ship It

This script is called by GitHub Actions after the smoke tests pass.
It loads the golden test set, runs the eval harness, and exits with
code 1 if the pass rate falls below 0.7 (70%).

Why a standalone script instead of a pytest test?
  - pytest collects tests in parallel and doesn't guarantee run order
  - This script is a single sequential gate: run → score → pass/fail
  - It mirrors how production teams run evals in CI: one job, one verdict

Usage:
    python week-4-launch/feature-12-ship-it/tests/run_eval_ci.py

Environment variables required:
    LLM_PROVIDER   — e.g. groq
    GROQ_API_KEY   — your Groq API key (set as a GitHub secret)
    GROQ_MODEL     — e.g. llama-3.3-70b-versatile
    EVAL_REQUEST_INTERVAL_SECONDS — delay before each LLM call (default: 6)

Each standalone run uses a fresh temporary Chroma directory instead of
VECTOR_DB_PATH from the application environment.
"""
import asyncio
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

# Add repo root so shared/ is importable.
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

CASES_PATH = Path(__file__).parent / "eval_cases_example.json"

PASS_RATE_THRESHOLD = 0.7
DEFAULT_REQUEST_INTERVAL_SECONDS = 6.0


def request_interval() -> float:
    raw = os.environ.get("EVAL_REQUEST_INTERVAL_SECONDS", str(DEFAULT_REQUEST_INTERVAL_SECONDS))
    try:
        seconds = float(raw)
    except ValueError as exc:
        raise ValueError("EVAL_REQUEST_INTERVAL_SECONDS must be a finite non-negative number") from exc
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("EVAL_REQUEST_INTERVAL_SECONDS must be a finite non-negative number")
    return seconds


def paced_call(original_call, seconds: float):
    async def call(*args, **kwargs):
        if seconds:
            await asyncio.sleep(seconds)
        return await original_call(*args, **kwargs)
    return call


async def main() -> int:
    from shared import eval_harness, llm_client, router
    from shared.eval_harness import EvalCase, run_eval

    if not CASES_PATH.exists():
        print(f"[eval-ci] ERROR: eval cases file not found at {CASES_PATH}", flush=True)
        return 1

    raw = json.loads(CASES_PATH.read_text())
    cases = [EvalCase(**c) for c in raw]

    seconds = request_interval()
    call = paced_call(llm_client.call_llm, seconds)
    print(f"[eval-ci] Running {len(cases)} eval cases (LLM delay: {seconds:g}s) ...", flush=True)
    # Both modules import call_llm by name. Pace both classification and
    # answer generation, and restore their original bindings on exit.
    with patch.object(router, "call_llm", call), patch.object(eval_harness, "call_llm", call):
        report = await run_eval(cases)

    print(f"[eval-ci] Results: {report.passed}/{report.total} passed  (pass_rate={report.pass_rate:.2f})", flush=True)

    for result in report.cases:
        status = "PASS" if result.passed else "FAIL"
        print(f"  [{status}] {result.case_id}", flush=True)
        if not result.passed and result.checks_failed:
            for reason in result.checks_failed:
                print(f"         - {reason}", flush=True)

    if report.pass_rate < PASS_RATE_THRESHOLD:
        print(
            f"\n[eval-ci] FAILED — pass rate {report.pass_rate:.2f} is below threshold {PASS_RATE_THRESHOLD:.2f}",
            flush=True,
        )
        return 1

    print(
        f"\n[eval-ci] PASSED — pass rate {report.pass_rate:.2f} meets threshold {PASS_RATE_THRESHOLD:.2f}",
        flush=True,
    )
    return 0


def standalone_main() -> int:
    # Set the path before importing shared.config or the vector store.
    # The temporary directory is owned only by this invocation; no existing
    # database is opened or removed. This entry point is intended for a fresh
    # standalone process, not for use inside the running web application.
    try:
        request_interval()
    except ValueError as exc:
        print(f"[eval-ci] ERROR: {exc}", file=sys.stderr, flush=True)
        return 1
    with tempfile.TemporaryDirectory(prefix="aibootcamp-eval-") as db_path:
        with patch.dict(os.environ, {"VECTOR_DB_PATH": db_path}):
            return asyncio.run(main())


if __name__ == "__main__":
    sys.exit(standalone_main())
