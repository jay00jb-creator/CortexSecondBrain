"""End-to-end API flow against a running stack (docker compose up).

Run inside the api container:  pytest -m integration
Requires: Postgres, Redis, MinIO, and a Celery worker all running.
"""

import os
import time
import uuid

import httpx
import pytest

pytestmark = pytest.mark.integration

BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")


@pytest.fixture(scope="module")
def client():
    with httpx.Client(base_url=BASE_URL, timeout=30) as c:
        yield c


@pytest.fixture(scope="module")
def session(client):
    """Register a fresh user and return (headers, workspace_id)."""
    email = f"test-{uuid.uuid4().hex[:10]}@example.com"
    register = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "s3cret-pass!", "display_name": "Integration Tester"},
    )
    assert register.status_code == 201, register.text
    workspace_id = register.json()["workspace"]["id"]

    token_response = client.post(
        "/api/v1/auth/token", json={"email": email, "password": "s3cret-pass!"}
    )
    assert token_response.status_code == 200, token_response.text
    token = token_response.json()["access_token"]

    headers = {"Authorization": f"Bearer {token}", "X-Workspace-Id": workspace_id}
    return headers, workspace_id


def test_me(client, session):
    headers, workspace_id = session
    response = client.get("/api/v1/me", headers={"Authorization": headers["Authorization"]})
    assert response.status_code == 200
    body = response.json()
    assert body["memberships"][0]["workspace"]["id"] == workspace_id
    assert body["memberships"][0]["role"] == "owner"


def test_auth_required(client):
    assert client.get("/api/v1/notes").status_code == 401


def test_wrong_password_rejected(client, session):
    response = client.post(
        "/api/v1/auth/token", json={"email": "nobody@example.com", "password": "nope-nope"}
    )
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")


def test_note_crud_and_versions(client, session):
    headers, _ = session

    created = client.post(
        "/api/v1/notes",
        headers=headers,
        json={"title": "My first note", "content_md": "# Hello\n\nSome **content** here."},
    )
    assert created.status_code == 201, created.text
    note = created.json()
    assert note["status"] == "ready"

    updated = client.patch(
        f"/api/v1/notes/{note['id']}",
        headers=headers,
        json={"content_md": "# Hello v2\n\nEdited content.", "importance": 5},
    )
    assert updated.status_code == 200
    assert updated.json()["importance"] == 5

    versions = client.get(f"/api/v1/notes/{note['id']}/versions", headers=headers)
    assert versions.status_code == 200
    assert [v["version"] for v in versions.json()["items"]] == [2, 1]

    assert client.delete(f"/api/v1/notes/{note['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/notes/{note['id']}", headers=headers).status_code == 404


def test_full_text_search(client, session):
    headers, _ = session
    client.post(
        "/api/v1/notes",
        headers=headers,
        json={"title": "Kubernetes deployment guide", "content_md": "Rolling updates and probes."},
    )
    found = client.get("/api/v1/notes", headers=headers, params={"q": "kubernetes probes"})
    assert found.status_code == 200
    titles = [n["title"] for n in found.json()["items"]]
    assert "Kubernetes deployment guide" in titles


def test_tags_and_collections(client, session):
    headers, _ = session

    tag = client.post("/api/v1/tags", headers=headers, json={"name": "work", "color": "#ff0000"})
    assert tag.status_code == 201
    tag_id = tag.json()["id"]

    duplicate = client.post("/api/v1/tags", headers=headers, json={"name": "work"})
    assert duplicate.status_code == 409

    note = client.post(
        "/api/v1/notes",
        headers=headers,
        json={"title": "Tagged note", "content_md": "body", "tag_ids": [tag_id]},
    ).json()
    assert [t["id"] for t in note["tags"]] == [tag_id]

    collection = client.post("/api/v1/collections", headers=headers, json={"name": "Projects"})
    assert collection.status_code == 201
    collection_id = collection.json()["id"]

    added = client.post(
        f"/api/v1/collections/{collection_id}/notes", headers=headers, json={"note_id": note["id"]}
    )
    assert added.status_code == 204

    in_collection = client.get(
        "/api/v1/notes", headers=headers, params={"collection_id": collection_id}
    )
    assert [n["id"] for n in in_collection.json()["items"]] == [note["id"]]


def test_upload_markdown_pipeline(client, session):
    headers, _ = session
    content = b"# Uploaded Doc\n\nThis came from a file upload.\n"
    accepted = client.post(
        "/api/v1/ingest/upload",
        headers=headers,
        files={"file": ("readme.md", content, "text/markdown")},
    )
    assert accepted.status_code == 202, accepted.text
    body = accepted.json()

    deadline = time.time() + 60
    job = None
    while time.time() < deadline:
        job = client.get(f"/api/v1/jobs/{body['job_id']}", headers=headers).json()
        if job["status"] in ("completed", "failed"):
            break
        time.sleep(1)
    assert job is not None and job["status"] == "completed", f"job: {job}"

    note = client.get(f"/api/v1/notes/{body['note_id']}", headers=headers).json()
    assert note["status"] == "ready"
    assert note["title"] == "Uploaded Doc"
    assert "file upload" in note["content_md"]
    assert len(note["attachments"]) == 1


def test_workspace_isolation(client, session):
    headers, _ = session
    email = f"intruder-{uuid.uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "intruder-pass!", "display_name": "Intruder"},
    )
    token = client.post(
        "/api/v1/auth/token", json={"email": email, "password": "intruder-pass!"}
    ).json()["access_token"]

    # Intruder uses the victim's workspace id with their own token → 403
    response = client.get(
        "/api/v1/notes",
        headers={"Authorization": f"Bearer {token}", "X-Workspace-Id": headers["X-Workspace-Id"]},
    )
    assert response.status_code == 403
