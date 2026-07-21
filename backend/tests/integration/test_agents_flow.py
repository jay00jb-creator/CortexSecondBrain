"""Phase 4 end-to-end: AI settings API + Agent Studio runs (real Ollama, CPU-slow)."""

import json
import os
import time
import uuid

import httpx
import pytest

pytestmark = pytest.mark.integration

BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")
OLLAMA_URL = os.environ.get("OLLAMA_BASE_URL", "http://host.docker.internal:11434")
# The workspace defaults come from the API's environment — assert against the
# actual configuration instead of hardcoding one model name.
DEFAULT_CHAT = os.environ.get("MODEL_CHAT", "ollama:qwen2.5:3b")
DEFAULT_FAST = os.environ.get("MODEL_FAST", "ollama:qwen2.5:3b")

RUNBOOK = """# Backup runbook for edge gateways

Our edge gateways back up nightly at 02:00 IST to the litmus-edge-backups S3 bucket.
The retention policy keeps 30 daily snapshots. Restores are rehearsed quarterly by
Kavita Rao. The backup agent is a systemd timer called edge-backup.timer.
"""


def _ollama_up() -> bool:
    try:
        return httpx.get(f"{OLLAMA_URL}/api/version", timeout=5).status_code == 200
    except httpx.HTTPError:
        return False


@pytest.fixture(scope="module")
def client():
    with httpx.Client(base_url=BASE_URL, timeout=120) as c:
        yield c


@pytest.fixture(scope="module")
def session(client):
    if not _ollama_up():
        pytest.skip("Ollama is not reachable — agent integration tests need it")
    email = f"agents-{uuid.uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "agents-pass-1!", "display_name": "Agent Tester"},
    )
    token = client.post(
        "/api/v1/auth/token", json={"email": email, "password": "agents-pass-1!"}
    ).json()["access_token"]
    me = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).json()
    return {
        "Authorization": f"Bearer {token}",
        "X-Workspace-Id": me["memberships"][0]["workspace"]["id"],
    }


@pytest.fixture(scope="module")
def enriched_note(client, session):
    note = client.post(
        "/api/v1/notes", headers=session,
        json={"title": "Backup runbook", "content_md": RUNBOOK},
    ).json()
    deadline = time.time() + 300
    while time.time() < deadline:
        response = client.get(f"/api/v1/notes/{note['id']}/enrichment", headers=session)
        if response.status_code == 200 and response.json()["status"] in ("done", "failed"):
            break
        time.sleep(3)
    return note


def _consume_sse(response) -> dict[str, list]:
    events: dict[str, list] = {}
    current = None
    for line in response.iter_lines():
        if line.startswith("event:"):
            current = line.split(":", 1)[1].strip()
        elif line.startswith("data:") and current:
            events.setdefault(current, []).append(line[5:].strip())
    return events


# --- AI settings ---

def test_ai_settings_defaults(client, session):
    settings = client.get("/api/v1/ai/settings", headers=session).json()
    assert settings["model_chat"] == DEFAULT_CHAT
    assert settings["embedding_dim"] == 768
    assert settings["anthropic_key_set"] is False


def test_ai_models_discovery(client, session):
    models = client.get("/api/v1/ai/models", headers=session).json()
    assert models["ollama_reachable"] is True
    names = [m["name"] for m in models["ollama_models"]]
    if DEFAULT_CHAT.startswith("ollama:"):
        configured = DEFAULT_CHAT.removeprefix("ollama:")
        assert any(configured in n or n in configured for n in names), (
            f"configured chat model '{configured}' not in Ollama: {names}"
        )
    assert any("nomic-embed-text" in n for n in names)


def test_ai_settings_update_and_clear(client, session):
    # Override, verify, then clear back to default
    updated = client.patch(
        "/api/v1/ai/settings", headers=session, json={"model_fast": DEFAULT_FAST}
    )
    assert updated.status_code == 200
    cleared = client.patch("/api/v1/ai/settings", headers=session, json={"model_fast": ""})
    assert cleared.json()["model_fast"] == DEFAULT_FAST


def test_ai_settings_rejects_bad_model_string(client, session):
    response = client.patch(
        "/api/v1/ai/settings", headers=session, json={"model_chat": "not-a-model-string"}
    )
    assert response.status_code == 422


def test_ai_test_embedding(client, session):
    result = client.post(
        "/api/v1/ai/test", headers=session, json={"kind": "embedding"}
    ).json()
    assert result["ok"] is True
    assert result["dimensions"] == 768


# --- Agent Studio ---

def test_templates_seeded(client, session):
    agents = client.get("/api/v1/agents", headers=session).json()
    names = [a["name"] for a in agents["items"]]
    assert "Research Agent" in names and "Code Assistant" in names
    assert "search_notes" in agents["tool_catalog"]


def test_agent_crud_validation(client, session):
    bad = client.post(
        "/api/v1/agents", headers=session,
        json={"name": "X", "role": "r", "goal": "g", "tools": ["rm_rf"]},
    )
    assert bad.status_code == 422


def test_custom_agent_answer_run(client, session, enriched_note):
    agent = client.post(
        "/api/v1/agents", headers=session,
        json={
            "name": "Ops Answerer", "icon": "🛠", "role": "Operations engineer",
            "goal": "Answer operations questions from the runbooks",
            "tools": ["search_notes", "read_note"], "output_type": "answer",
        },
    ).json()

    with client.stream(
        "POST", f"/api/v1/agents/{agent['id']}/run", headers=session,
        json={"input": "What time do the edge gateway backups run and where do they go?"},
        timeout=420,
    ) as response:
        assert response.status_code == 200
        events = _consume_sse(response)

    assert "run_start" in events and "run_end" in events
    end = json.loads(events["run_end"][-1])
    assert end["status"] == "completed", f"events: {list(events)}"
    assert "tool_call" in events, "agent never used a tool"
    answer = "".join(json.loads(d)["text"] for d in events.get("delta", []))
    assert "02:00" in answer or "litmus-edge-backups" in answer, f"answer: {answer!r}"


def test_draft_agent_creates_reviewable_note(client, session, enriched_note):
    agent = client.post(
        "/api/v1/agents", headers=session,
        json={
            "name": "Brief Writer", "icon": "📝", "role": "Writer",
            "goal": "Write short briefs from the knowledge base",
            "tools": ["search_notes", "create_draft_note"], "output_type": "draft",
        },
    ).json()

    with client.stream(
        "POST", f"/api/v1/agents/{agent['id']}/run", headers=session,
        json={"input": "Write a short brief about our backup procedures"},
        timeout=420,
    ) as response:
        events = _consume_sse(response)

    assert "draft_created" in events, f"events: {list(events)}"
    draft_info = json.loads(events["draft_created"][0])

    note = client.get(f"/api/v1/notes/{draft_info['note_id']}", headers=session).json()
    assert note["is_draft"] is True

    # Drafts are excluded from search until published
    hits = client.post(
        "/api/v1/search", headers=session,
        json={"query": "backup brief", "mode": "keyword"},
    ).json()
    assert all(h["note_id"] != draft_info["note_id"] for h in hits["items"])

    published = client.patch(
        f"/api/v1/notes/{draft_info['note_id']}", headers=session, json={"is_draft": False}
    ).json()
    assert published["is_draft"] is False


def test_agent_conversation_binding(client, session):
    agents = client.get("/api/v1/agents", headers=session).json()["items"]
    code_assistant = next(a for a in agents if a["name"] == "Code Assistant")
    conversation = client.post(
        "/api/v1/conversations", headers=session, json={"agent_id": code_assistant["id"]}
    )
    assert conversation.status_code == 201
    assert conversation.json()["agent"] == code_assistant["id"]
