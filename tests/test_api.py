import os
import shutil

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///./test_devlearn.db"
os.environ["UPLOAD_DIR"] = "./test_uploads"
os.environ["DEFAULT_ADMIN_EMAIL"] = "admin@devlearn.dev"
os.environ["DEFAULT_ADMIN_PASSWORD"] = "Admin@123"

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.database.base import Base
from app.database.seed import seed_database
from app.database.session import SessionLocal, engine
from app.main import app


@pytest.fixture(scope="module")
def client():
    get_settings.cache_clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()

    with TestClient(app) as tc:
        yield tc

    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists("./test_devlearn.db"):
        os.remove("./test_devlearn.db")
    if os.path.exists("./test_uploads"):
        shutil.rmtree("./test_uploads", ignore_errors=True)


def _admin_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@devlearn.dev", "password": "Admin@123"},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_public_visitors_can_read_search_comment_and_download_without_auth(client: TestClient):
    assert client.get("/health").status_code == 200

    # Browse & search articles without registration
    articles = client.get("/api/v1/articles").json()
    assert articles["total"] >= 4
    slug = articles["items"][0]["slug"]

    search = client.get("/api/v1/articles?q=FastAPI").json()
    assert search["total"] >= 1

    detail = client.get(f"/api/v1/articles/{slug}")
    assert detail.status_code == 200

    # Like & comment without registration
    like_res = client.post(f"/api/v1/articles/{slug}/like")
    assert like_res.status_code == 200

    comment_res = client.post(
        f"/api/v1/articles/{slug}/comments",
        json={"author_name": "Visitor Dev", "content": "Super helpful tutorial!"},
    )
    assert comment_res.status_code == 201

    # Browse & download study resource without registration
    resources = client.get("/api/v1/resources").json()
    assert resources["total"] >= 3
    res_id = resources["items"][0]["id"]
    dl = client.get(f"/api/v1/resources/{res_id}/download")
    assert dl.status_code == 200
    assert len(dl.content) > 0


def test_admin_endpoints_require_authentication(client: TestClient):
    assert client.get("/api/v1/admin/overview").status_code == 401
    assert client.post("/api/v1/categories", json={"name": "Blocked"}).status_code == 401
    assert client.post(
        "/api/v1/articles",
        json={"title": "Blocked", "content": "Should fail without token"},
    ).status_code == 401


def test_admin_can_manage_categories_articles_resources_and_comments(client: TestClient):
    headers = _admin_headers(client)

    # Overview KPIs
    ov = client.get("/api/v1/admin/overview", headers=headers)
    assert ov.status_code == 200
    assert ov.json()["total_articles"] >= 4

    # Category CRUD
    cat_res = client.post(
        "/api/v1/categories",
        headers=headers,
        json={"name": "Docker & CI", "description": "Container workflows", "color": "#0ea5e9"},
    )
    assert cat_res.status_code == 201
    cat_id = cat_res.json()["id"]

    cat_upd = client.put(
        f"/api/v1/categories/{cat_id}",
        headers=headers,
        json={"name": "Docker & DevOps"},
    )
    assert cat_upd.status_code == 200
    assert cat_upd.json()["name"] == "Docker & DevOps"

    # Article CRUD
    art_res = client.post(
        "/api/v1/articles",
        headers=headers,
        json={
            "title": "Docker Multi-Stage Builds Guide",
            "content": "Learn how to shrink Python and Next.js container images cleanly.",
            "content_type": "tutorial",
            "category_id": cat_id,
            "tags": ["Docker", "CI/CD"],
            "status": "draft",
        },
    )
    assert art_res.status_code == 201
    art_id = art_res.json()["id"]

    art_pub = client.put(
        f"/api/v1/articles/{art_id}",
        headers=headers,
        json={"status": "published"},
    )
    assert art_pub.status_code == 200
    assert art_pub.json()["status"] == "published"

    # File upload / download / delete
    up_res = client.post(
        "/api/v1/resources",
        headers=headers,
        data={
            "title": "Docker Cheat Sheet",
            "description": "Essential Docker commands",
            "resource_type": "cheatsheet",
            "category_id": str(cat_id),
            "is_published": "true",
        },
        files={"file": ("docker-cheatsheet.md", b"# Docker Cheat Sheet\n\ndocker ps\n", "text/markdown")},
    )
    assert up_res.status_code == 201
    res_id = up_res.json()["id"]

    dl = client.get(f"/api/v1/resources/{res_id}/download")
    assert dl.status_code == 200
    assert b"docker ps" in dl.content

    # Simulate ephemeral disk wipe (e.g. serverless cold start) and confirm download still works from DB
    shutil.rmtree("./test_uploads", ignore_errors=True)
    dl_after_wipe = client.get(f"/api/v1/resources/{res_id}/download")
    assert dl_after_wipe.status_code == 200
    assert b"docker ps" in dl_after_wipe.content

    # Confirm seeded resource also recovers after ephemeral disk wipe
    seeded = client.get("/api/v1/resources").json()["items"]
    seeded_id = next(item["id"] for item in seeded if item["id"] != res_id)
    dl_seed_after_wipe = client.get(f"/api/v1/resources/{seeded_id}/download")
    assert dl_seed_after_wipe.status_code == 200
    assert len(dl_seed_after_wipe.content) > 0

    # Comment moderation
    comments = client.get("/api/v1/admin/comments", headers=headers).json()
    assert len(comments) >= 1
    cid = comments[0]["id"]
    mod = client.patch(f"/api/v1/admin/comments/{cid}", headers=headers, json={"is_approved": False})
    assert mod.status_code == 200
    assert mod.json()["is_approved"] is False

    # Cleanup
    assert client.delete(f"/api/v1/admin/comments/{cid}", headers=headers).status_code == 200
    assert client.delete(f"/api/v1/resources/{res_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/v1/articles/{art_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/v1/categories/{cat_id}", headers=headers).status_code == 200
