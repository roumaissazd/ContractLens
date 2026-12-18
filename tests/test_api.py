import json
import time

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from contractlens import api
from contractlens.llm import FakeLLM

ANSWER = json.dumps({"items": [{
    "type": "obligation", "party": "Customer", "summary": "Pay the fee",
    "quote": "The Customer shall pay the annual fee of 120,000 EUR within 30 days of receiving the invoice.",
    "amount": "120,000 EUR", "time_limit": "within 30 days",
}]})


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api, "llm_factory", lambda provider, model: FakeLLM([ANSWER] * 20))
    api.jobs.clear()
    return TestClient(api.app)


def wait_for(client, job_id, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("done", "error"):
            return job
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_config_lists_providers_prompts_and_samples(client):
    config = client.get("/api/config").json()
    assert config["default_prompt"] == "v2"
    assert "groq" in config["providers"]
    assert "service_agreement.txt" in config["samples"]
    assert "openai/gpt-oss-20b" in config["models"]["groq"]


def test_chosen_model_is_passed_to_the_llm(client, monkeypatch):
    seen = []
    monkeypatch.setattr(api, "llm_factory", lambda provider, model: seen.append(model) or FakeLLM([]))
    job_id = client.post("/api/jobs/sample/service_agreement.txt?model=openai/gpt-oss-20b").json()["id"]
    wait_for(client, job_id)
    assert seen == ["openai/gpt-oss-20b"]


def test_upload_runs_a_job_until_done(client):
    text = b"Article 1 - Payment\nThe Customer shall pay the annual fee of 120,000 EUR within 30 days of receiving the invoice."
    response = client.post("/api/jobs", files={"file": ("contract.txt", text, "text/plain")},
                           data={"provider": "groq", "prompt": "v2"})
    assert response.status_code == 200

    job = wait_for(client, response.json()["id"])

    assert job["status"] == "done", job["error"]
    assert job["filename"] == "contract.txt"
    assert job["done"] == job["total"] >= 1
    items = job["result"]["items"]
    assert len(items) == 1 and items[0]["verified"] is True
    assert "Article 1 - Payment" in job["text"]


def test_sample_job_detects_the_injection(client):
    job = wait_for(client, client.post("/api/jobs/sample/service_agreement.txt").json()["id"])
    assert "prompt_injection" in [w["kind"] for w in job["result"]["warnings"]]


@pytest.mark.parametrize("name,content,status", [
    ("virus.exe", b"x", 400),
    ("empty.txt", b"", 400),
])
def test_rejects_bad_uploads(client, name, content, status):
    response = client.post("/api/jobs", files={"file": (name, content, "application/octet-stream")})
    assert response.status_code == status


def test_rejects_too_large_upload(client, monkeypatch):
    monkeypatch.setattr(api, "MAX_UPLOAD_BYTES", 10)
    response = client.post("/api/jobs", files={"file": ("big.txt", b"x" * 50, "text/plain")})
    assert response.status_code == 413


def test_rejects_unknown_prompt_and_sample_path_traversal(client):
    files = {"file": ("c.txt", b"text", "text/plain")}
    assert client.post("/api/jobs", files=files, data={"prompt": "v9"}).status_code == 400
    assert client.post("/api/jobs", files=files, data={"model": "gpt-99"}).status_code == 400
    response = client.post("/api/jobs/sample/..%2F.env")
    assert response.status_code in (404, 405) and "GROQ" not in response.text


def test_llm_error_is_reported_in_the_job(client, monkeypatch):
    def broken(provider, model):
        raise RuntimeError("Set GROQ_API_KEY")
    monkeypatch.setattr(api, "llm_factory", broken)
    job = wait_for(client, client.post("/api/jobs/sample/service_agreement.txt").json()["id"])
    assert job["status"] == "error" and "GROQ_API_KEY" in job["error"]


def test_unknown_job_is_404(client):
    assert client.get("/api/jobs/nope").status_code == 404


def test_export_keeps_human_review_status(client, tmp_path):
    result = {"source": "contrat.pdf", "model": "fake", "items": [
        {"type": "right", "party": "Client", "summary": "s", "quote": "q", "status": "accepted"},
    ]}
    response = client.post("/api/export/xlsx", json=result)

    assert response.status_code == 200
    assert "contrat_contractlens.xlsx" in response.headers["content-disposition"]
    path = tmp_path / "out.xlsx"
    path.write_bytes(response.content)
    rows = list(load_workbook(path)["Items"].iter_rows(values_only=True))
    assert rows[1][0] == "right" and "accepted" in rows[1]
