import hashlib

from fastapi.testclient import TestClient

from app import main
from app.main import User, hasher


def test_private_routes_require_login(client):
    assert client.get("/api/v1/files").status_code == 401
    assert client.get("/api/v1/dashboard/stats").status_code == 401


def test_user_data_is_isolated(signed_in):
    with main.SessionLocal() as db:
        db.add(User(username="second", password_hash=hasher.hash("a separate test password"), role="user"))
        db.commit()

    folder = signed_in.post("/api/v1/folders", json={"name": "Private"}).json()
    uploaded = signed_in.post(
        "/api/v1/files/upload",
        files={"file": ("private.txt", b"private contents", "text/plain")},
    ).json()

    second = TestClient(main.app)
    login = second.post(
        "/api/v1/auth/login",
        json={"username": "second", "password": "a separate test password"},
    )
    assert login.status_code == 200
    assert login.json()["role"] == "user"
    assert second.get("/api/v1/files").json() == {"folders": [], "files": []}
    assert second.get(f"/api/v1/files?folder_id={folder['id']}").status_code == 404
    assert second.get(f"/api/v1/files/{uploaded['id']}/download").status_code == 404


def test_login_rejects_invalid_password(client):
    response = client.post("/api/v1/auth/login", json={"username": "admin", "password": "incorrect"})
    assert response.status_code == 401
    assert "haven_session" not in client.cookies


def test_login_rate_limit(client):
    for _ in range(5):
        assert client.post("/api/v1/auth/login", json={"username": "admin", "password": "incorrect"}).status_code == 401
    limited = client.post("/api/v1/auth/login", json={"username": "admin", "password": "correct horse battery staple"})
    assert limited.status_code == 429


def test_upload_download_trash_restore_and_delete(signed_in):
    content = b"HAVEN keeps this data locally\n" * 1024
    uploaded = signed_in.post("/api/v1/files/upload", files={"file": ("notes.txt", content, "text/plain")})
    assert uploaded.status_code == 200
    item = uploaded.json()
    assert item["sha256"] == hashlib.sha256(content).hexdigest()

    downloaded = signed_in.get(f"/api/v1/files/{item['id']}/download")
    assert downloaded.content == content

    assert signed_in.delete(f"/api/v1/files/{item['id']}").status_code == 200
    assert signed_in.get(f"/api/v1/files/{item['id']}/download").status_code == 404
    assert signed_in.post(f"/api/v1/files/{item['id']}/restore").status_code == 200
    assert signed_in.get(f"/api/v1/files/{item['id']}/download").content == content

    assert signed_in.delete(f"/api/v1/files/{item['id']}").status_code == 200
    assert signed_in.delete(f"/api/v1/files/{item['id']}/permanent").status_code == 200
    assert signed_in.get(f"/api/v1/files/{item['id']}").status_code == 404


def test_state_changing_requests_require_csrf(client):
    response = client.post("/api/v1/auth/login", json={"username": "admin", "password": "correct horse battery staple"})
    assert response.status_code == 200
    client.headers.pop("X-CSRF-Token", None)
    assert client.post("/api/v1/folders", json={"name": "Private"}).status_code == 403


def test_cors_accepts_both_local_frontend_addresses(client):
    for origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
        response = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-csrf-token",
            },
        )
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin


def test_password_change_rotates_access(signed_in):
    changed = signed_in.post("/api/v1/auth/change-password", json={
        "current_password": "correct horse battery staple",
        "new_password": "a different safe password",
    })
    assert changed.status_code == 200
    assert signed_in.get("/api/v1/auth/me").status_code == 401
    assert signed_in.post("/api/v1/auth/login", json={
        "username": "admin", "password": "correct horse battery staple",
    }).status_code == 401
    assert signed_in.post("/api/v1/auth/login", json={
        "username": "admin", "password": "a different safe password",
    }).status_code == 200


def test_file_can_be_moved_between_folders(signed_in):
    folder = signed_in.post("/api/v1/folders", json={"name": "Archive"}).json()
    item = signed_in.post("/api/v1/files/upload", files={"file": ("move.txt", b"contents", "text/plain")}).json()
    moved = signed_in.patch(f"/api/v1/files/{item['id']}", json={"folder_id": folder["id"]})
    assert moved.status_code == 200
    assert moved.json()["folder_id"] == folder["id"]
    assert signed_in.get(f"/api/v1/files?folder_id={folder['id']}").json()["files"][0]["id"] == item["id"]


def test_folder_delete_restores_nested_contents(signed_in):
    root = signed_in.post("/api/v1/folders", json={"name": "Documents"}).json()
    nested = signed_in.post("/api/v1/folders", json={"name": "Invoices", "parent_id": root["id"]}).json()
    uploaded = signed_in.post("/api/v1/files/upload", data={"folder_id": nested["id"]}, files={"file": ("invoice.txt", b"invoice", "text/plain")})
    assert uploaded.status_code == 200
    assert signed_in.delete(f"/api/v1/folders/{root['id']}").status_code == 200
    assert signed_in.get("/api/v1/trash").json()["files"][0]["name"] == "invoice.txt"
    assert signed_in.post(f"/api/v1/folders/{root['id']}/restore").status_code == 200
    listing = signed_in.get(f"/api/v1/files?folder_id={nested['id']}").json()
    assert [f["name"] for f in listing["files"]] == ["invoice.txt"]


def test_folder_cannot_be_moved_into_descendant(signed_in):
    root = signed_in.post("/api/v1/folders", json={"name": "Parent"}).json()
    child = signed_in.post("/api/v1/folders", json={"name": "Child", "parent_id": root["id"]}).json()
    response = signed_in.patch(f"/api/v1/folders/{root['id']}", json={"parent_id": child["id"]})
    assert response.status_code == 400
