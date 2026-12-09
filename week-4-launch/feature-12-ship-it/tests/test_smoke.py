"""Credential-free HTTP regression tests against both completed starter apps."""
import asyncio
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
APPS = [
    ROOT / "week-4-launch/feature-11-production-design/starter/main.py",
    ROOT / "week-4-launch/feature-12-ship-it/starter/app/main.py",
]

@pytest.fixture(params=APPS, ids=["feature11", "feature12"])
def client(request, monkeypatch):
    spec = importlib.util.spec_from_file_location("bootcamp_test_app", request.param)
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, mod)
    spec.loader.exec_module(mod)

    async def no_startup_network():
        pass

    async def fake_llm(*args, **kwargs):
        if kwargs.get("response_format"):
            return SimpleNamespace(content='{"intent":"general_question","answer":"test","confidence":0.9,"sources_needed":false}')
        return SimpleNamespace(content="test response")

    async def fake_agent(**kwargs):
        return {"answer": "test agent"}

    async def fake_eval(cases):
        assert cases
        return mod.EvalReport(total=1, passed=1, failed=0, pass_rate=1.0, cases=[{
            "case_id": "mock-001", "question": "What is a Pod?", "passed": True,
            "actual_intent": "general_question", "actual_source": "llm",
            "actual_answer": "A Pod contains one or more containers.",
            "checks_passed": ["intent", "source"], "checks_failed": [],
        }], ran_at="2026-01-01T00:00:00Z")

    monkeypatch.setattr(mod, "check_provider_config", no_startup_network)
    monkeypatch.setattr(mod, "call_llm", fake_llm)
    monkeypatch.setattr(mod, "run_agent_with_mcp", fake_agent)
    monkeypatch.setattr(mod, "run_eval", fake_eval)
    with TestClient(mod.app) as c:
        yield c, mod


def test_health_ui_metrics_and_request_id(client):
    c, mod = client
    before = c.get("/api/metrics").json()["total_requests"]
    response = c.get("/api/health", headers={"X-Request-ID": "sre-test"})
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["X-Request-ID"] == "sre-test"
    assert c.get("/").status_code == 200
    assert c.get("/api/provider-info").status_code == 200
    assert c.get("/api/metrics").json()["total_requests"] > before
    assert c.get("/api/health").headers["X-Request-ID"]


def test_chat_rate_limit_and_body(client):
    c, _ = client
    for _ in range(60):
        r = c.post("/api/chat", json={"message": "What is a Pod?"})
        assert r.status_code == 200, r.text
        assert r.json()["response"] == "test response"
    assert c.post("/api/chat", json={"message": "test"}).status_code == 429


def test_structured_and_agent_transaction(client):
    c, _ = client
    r = c.post("/api/chat/structured", json={"message": "test"})
    assert r.status_code == 200, r.text
    assert r.json()["answer"] == "test"
    session = c.post("/api/sessions")
    assert session.status_code == 200
    sid = session.json().get("session_id") or session.json().get("id")
    assert sid
    for _ in range(30):
        r = c.post(f"/api/sessions/{sid}/agent/run", json={"message": "test"})
        assert r.status_code == 200, r.text
    assert c.post(f"/api/sessions/{sid}/agent/run", json={"message": "test"}).status_code == 429


def test_eval_transaction_and_missing_file(client, monkeypatch, tmp_path):
    c, mod = client
    r = c.post("/api/eval/run")
    assert r.status_code == 200, r.text
    assert r.json()["pass_rate"] == 1.0
    assert c.get("/api/eval/last").json() == r.json()
    monkeypatch.setattr(mod, "_EVAL_CASES_PATH", tmp_path / "missing.json")
    assert c.post("/api/eval/run").status_code == 404
    mod._EVAL_CASES_PATH.write_text("not valid json")
    assert c.post("/api/eval/run").status_code == 500


def test_multimodal_provider_fallback_and_vision(client, monkeypatch):
    c, mod = client
    async def transcribe(*args, **kwargs):
        return "What is a Pod?"
    async def no_tts(*args, **kwargs):
        raise NotImplementedError
    async def vision(*args, **kwargs):
        return SimpleNamespace(content="test image analysis", model="mock-vision")
    async def smart(*args, **kwargs):
        return SimpleNamespace(answer="test response", source="llm", chunks_used=[], confidence=0.9, retrieval_method="none")
    monkeypatch.setattr(mod, "transcribe_audio", transcribe)
    monkeypatch.setattr(mod, "synthesize_speech", no_tts)
    monkeypatch.setattr(mod, "analyze_image", vision)
    monkeypatch.setattr(mod, "smart_chat", smart)
    r = c.post("/api/chat/multimodal", data={"session_id": "mock-session"}, files={"audio": ("test.webm", b"mock", "audio/webm")})
    assert r.status_code == 200, r.text
    assert r.json()["modality"] == "voice"
    assert r.json()["audio_base64"] == ""
    assert r.json()["audio_mime"] is None
    r = c.post("/api/vision/analyze", files={"image": ("test.png", b"mock", "image/png")})
    assert r.status_code == 200, r.text
    assert r.json()["answer"] == "test image analysis"


def test_eval_classifier_contract_and_isolated_retrieval(monkeypatch):
    from shared import eval_harness as h
    async def classify(question):
        return {"query_type": "domain", "needs_retrieval": True, "confidence": 0.9}
    def search(query, **kwargs):
        assert kwargs["filters"] == {"tenant_id": "__bootcamp_eval__"}
        assert kwargs["top_k"] == 5
        return []
    async def answer(messages):
        return SimpleNamespace(content="No internal runbook was provided.")
    monkeypatch.setattr(h, "classify_query", classify)
    monkeypatch.setattr(h, "vector_search", search)
    monkeypatch.setattr(h, "call_llm", answer)
    report = asyncio.run(h.run_eval([h.EvalCase(question="internal runbook?", expected_intent="domain_question", expected_source="rag", expected_answer_contains=["runbook"])]))
    assert report.pass_rate == 1.0
    assert report.cases[0].actual_intent == "domain_question"



@pytest.fixture
def eval_runner():
    path = ROOT / "week-4-launch/feature-12-ship-it/tests/run_eval_ci.py"
    spec = importlib.util.spec_from_file_location("bootcamp_eval_runner_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_eval_runner_isolates_database(eval_runner, monkeypatch, tmp_path):
    import os
    existing = tmp_path / "existing-db"
    existing.mkdir()
    marker = existing / "keep.txt"
    marker.write_text("preserve me")
    monkeypatch.setenv("VECTOR_DB_PATH", str(existing))
    monkeypatch.delenv("EVAL_REQUEST_INTERVAL_SECONDS", raising=False)
    paths = []

    async def fake_main():
        path = Path(os.environ["VECTOR_DB_PATH"])
        assert path.is_dir()
        assert path != existing
        paths.append(path)
        return 0

    monkeypatch.setattr(eval_runner, "main", fake_main)
    assert eval_runner.standalone_main() == 0
    assert eval_runner.standalone_main() == 0
    assert len(set(paths)) == 2
    assert all(not path.exists() for path in paths)
    assert os.environ["VECTOR_DB_PATH"] == str(existing)
    assert marker.read_text() == "preserve me"


def test_eval_request_pacing(eval_runner, monkeypatch):
    calls = []

    async def fake_sleep(seconds):
        calls.append(("sleep", seconds))

    async def fake_llm(value):
        calls.append(("llm", value))
        return value

    monkeypatch.delenv("EVAL_REQUEST_INTERVAL_SECONDS", raising=False)
    monkeypatch.setattr(eval_runner.asyncio, "sleep", fake_sleep)
    assert eval_runner.request_interval() == 6.0
    wrapped = eval_runner.paced_call(fake_llm, eval_runner.request_interval())

    async def exercise():
        assert await wrapped("classify") == "classify"
        assert await wrapped("answer") == "answer"

    asyncio.run(exercise())
    assert calls == [("sleep", 6.0), ("llm", "classify"),
                     ("sleep", 6.0), ("llm", "answer")]
    monkeypatch.setenv("EVAL_REQUEST_INTERVAL_SECONDS", "0")
    assert eval_runner.request_interval() == 0


@pytest.mark.parametrize("value", ["-1", "nan", "inf", "invalid"])
def test_eval_invalid_interval(eval_runner, monkeypatch, value):
    monkeypatch.setenv("EVAL_REQUEST_INTERVAL_SECONDS", value)
    assert eval_runner.standalone_main() == 1
