"""Exercise the 100 MB restart/checksum acceptance path against local Compose."""
from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
import time
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parents[2]
API = os.environ.get("HAVEN_API", "http://localhost:8000")


def read_env() -> dict[str, str]:
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


def main() -> None:
    env = read_env()
    username, password = env.get("ADMIN_USERNAME", "admin"), env.get("ADMIN_PASSWORD", "")
    if not password:
        raise SystemExit("Set ADMIN_PASSWORD in the project .env first.")
    item_id = None
    with tempfile.TemporaryDirectory(prefix="haven-acceptance-") as temp:
        source = Path(temp) / "haven-100mb-check.bin"
        expected = hashlib.sha256()
        block = os.urandom(1024 * 1024)
        with source.open("wb") as output:
            for _ in range(100):
                output.write(block)
                expected.update(block)

        with httpx.Client(base_url=API, timeout=180) as client:
            headers = {}
            try:
                login = client.post("/api/v1/auth/login", json={"username": username, "password": password})
                login.raise_for_status()
                csrf = client.cookies.get("haven_csrf")
                if not csrf:
                    raise RuntimeError("Login did not set the CSRF cookie.")
                headers = {"X-CSRF-Token": csrf}
                with source.open("rb") as content:
                    uploaded = client.post("/api/v1/files/upload", headers=headers, files={"file": (source.name, content, "application/octet-stream")})
                uploaded.raise_for_status()
                item_id = uploaded.json()["id"]
                print("Uploaded 100 MiB test object.")

                subprocess.run(["docker", "compose", "restart", "api"], cwd=ROOT, check=True)
                for _ in range(60):
                    try:
                        if client.get("/api/v1/health/ready", timeout=2).is_success:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(2)
                else:
                    raise RuntimeError("API did not become ready after restart.")
                client.get("/api/v1/auth/me").raise_for_status()

                actual = hashlib.sha256()
                with client.stream("GET", f"/api/v1/files/{item_id}/download") as response:
                    response.raise_for_status()
                    for chunk in response.iter_bytes():
                        actual.update(chunk)
                if actual.hexdigest() != expected.hexdigest():
                    raise RuntimeError("Downloaded checksum did not match the original file.")
                print(f"Persistence verified. SHA-256: {actual.hexdigest()}")
            finally:
                if item_id and headers:
                    try:
                        client.delete(f"/api/v1/files/{item_id}", headers=headers).raise_for_status()
                        client.delete(f"/api/v1/files/{item_id}/permanent", headers=headers).raise_for_status()
                    except httpx.HTTPError as cleanup_error:
                        print(f"Could not remove temporary acceptance file {item_id}: {cleanup_error}")

if __name__ == "__main__":
    main()
