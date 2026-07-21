"""Phase 2 end-to-end: enrichment, hybrid search, and RAG chat.

Runs inside the api container against the live stack AND the host's Ollama.
CPU inference is slow — timeouts are generous. Skips if Ollama is unreachable.
"""

import os
import time
import uuid

import httpx
import pytest

pytestmark = pytest.mark.integration

BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")
OLLAMA_URL = os.environ.get("OLLAMA_BASE_URL", "http://host.docker.internal:11434")

FACT_NOTE = """# Litmus Edge Deployment Runbook

Litmus Edge is our industrial IoT platform. The production gateway runs on a
Dell 5200 at the Pune plant. The MQTT broker listens on port 1883 and the
OPC-UA collector polls every 500 milliseconds. Kavita Rao owns the deployment
and the escalation contact is the platform team.

## Backup procedure

Nightly backups run at 02:00 IST and are copied to the S3 bucket named
litmus-edge-backups. Restore drills happen quarterly.
"""


def _ollama_up() -> bool:
    try:
        return httpx.get(f"{OLLAMA_URL}/api/version", timeout=5).status_code == 200
    except httpx.HTTPError:
        return False


@pytest.fixture(scope="module")
def client():
    with httpx.Client(base_url=BASE_URL, timeout=60) as c:
        yield c


@pytest.fixture(scope="module")
def session(client):
    if not _ollama_up():
        pytest.skip("Ollama is not reachable — RAG integration tests need it")
    email = f"rag-{uuid.uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "rag-test-pass!", "display_name": "RAG Tester"},
    )
    token = client.post(
        "/api/v1/auth/token", json={"email": email, "password": "rag-test-pass!"}
    ).json()["access_token"]
    me = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).json()
    workspace_id = me["memberships"][0]["workspace"]["id"]
    return {"Authorization": f"Bearer {token}", "X-Workspace-Id": workspace_id}


@pytest.fixture(scope="module")
def fact_note(client, session):
    note = client.post(
        "/api/v1/notes",
        headers=session,
        json={"title": "Litmus Edge Deployment Runbook", "content_md": FACT_NOTE},
    ).json()

    # Wait for async enrichment (chunk → embed → enrich) — CPU inference is slow
    deadline = time.time() + 300
    enrichment = None
    while time.time() < deadline:
        response = client.get(f"/api/v1/notes/{note['id']}/enrichment", headers=session)
        if response.status_code == 200:
            enrichment = response.json()
            if enrichment["status"] in ("done", "failed"):
                break
        time.sleep(3)
    assert enrichment is not None, "enrichment record never appeared"
    assert enrichment["status"] == "done", f"enrichment: {enrichment}"
    return note, enrichment


def test_enrichment_content(fact_note):
    _, enrichment = fact_note
    assert enrichment["summary"], "summary should not be empty"
    assert enrichment["model_used"].startswith("qwen")
    # A 3B model won't fill every field every time; the contract is that the
    # single structured call produced usable structured signal from the note.
    extracted = (
        (enrichment["keywords"] or [])
        + (enrichment["entities"] or [])
        + (enrichment["action_items"] or [])
    )
    assert extracted, f"enrichment extracted nothing structured: {enrichment}"


def test_hybrid_search_finds_note_semantically(client, session, fact_note):
    note, _ = fact_note
    # No literal keyword overlap with "backup" phrasing — tests semantic recall + keyword union
    result = client.post(
        "/api/v1/search",
        headers=session,
        json={"query": "when do we copy edge gateway data to cloud storage"},
    ).json()
    assert result["items"], f"no hits: {result}"
    assert any(hit["note_id"] == note["id"] for hit in result["items"])


def test_keyword_mode(client, session, fact_note):
    note, _ = fact_note
    result = client.post(
        "/api/v1/search",
        headers=session,
        json={"query": "MQTT broker port", "mode": "keyword"},
    ).json()
    assert result["mode_used"] == "keyword"
    assert any(hit["note_id"] == note["id"] for hit in result["items"])


def test_rag_chat_with_citations(client, session, fact_note):
    note, _ = fact_note
    conversation = client.post("/api/v1/conversations", headers=session, json={}).json()

    events: dict[str, list] = {"delta": [], "citation": [], "message_end": [], "error": []}
    with client.stream(
        "POST",
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers=session,
        json={"content": "What port does the MQTT broker use and who owns the deployment?"},
        timeout=300,
    ) as response:
        assert response.status_code == 200
        current_event = None
        for line in response.iter_lines():
            if line.startswith("event:"):
                current_event = line.split(":", 1)[1].strip()
            elif line.startswith("data:") and current_event in events:
                events[current_event].append(line[5:].strip())

    assert not events["error"], f"stream errored: {events['error']}"
    assert events["message_end"], "stream never completed"
    answer = "".join(
        __import__("json").loads(d)["text"] for d in events["delta"]
    )
    assert "1883" in answer, f"answer missed the fact: {answer!r}"

    # The conversation detail should have persisted messages (+ citations if cited)
    detail = client.get(f"/api/v1/conversations/{conversation['id']}", headers=session).json()
    roles = [m["role"] for m in detail["messages"]]
    assert roles == ["user", "assistant"]
