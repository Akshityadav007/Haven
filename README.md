# HAVEN

HAVEN is a private, multi-user cloud drive designed to keep personal data under the users' control. The first milestone is a reliable application that runs locally on the existing Windows 11 development machine. Build and validate the software before spending money on dedicated hardware or hosting.

## Initial product scope

- Sign in to an account with private files and folders scoped to that user.
- Browse folders and file metadata.
- Create folders, upload and download files, and delete and restore them.
- Keep file contents on a persistent local filesystem; keep metadata in PostgreSQL.
- Run the complete stack locally with Docker Compose.

Secure remote access, sharing, mobile applications, version history, and AI-powered search are later milestones. HAVEN is a standalone application with no cross-project service integrations. Do not expose it until the documented security gates are complete.

## Planned stack

- Frontend: Next.js
- API: Python and FastAPI
- Database: PostgreSQL, SQLAlchemy, Alembic
- Authentication: opaque server-managed sessions, Argon2id password hashes, CSRF-protected state changes
- Background work: Dramatiq with Redis when needed
- File data: local filesystem behind a storage interface
- Local orchestration: Docker Compose

Keep the first version a modular monolith. Avoid Kubernetes, distributed storage, microservices, and paid infrastructure unless the user explicitly approves a change.

## Development

See [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md), [DECISIONS.md](DECISIONS.md), and [docs/requirements.md](docs/requirements.md) for the project context.

## Run locally

1. Install Docker Desktop with Compose enabled.
2. Copy `.env.example` to `.env`. Set distinct, long `POSTGRES_PASSWORD` and `ADMIN_PASSWORD` values. Use URL-safe letters and numbers for the database password because it appears in `DATABASE_URL`.
3. Start with `docker compose up --build`.
4. Open [http://localhost:3000](http://localhost:3000) and sign in with the `ADMIN_USERNAME` and `ADMIN_PASSWORD` configured in `.env`.

The API docs are at [http://localhost:8000/docs](http://localhost:8000/docs). The web, API, and database ports bind to localhost only. Uploaded file bytes persist under `data/files`; PostgreSQL data persists in a Docker volume. Stop with `docker compose down`. This preserves data. **Do not run `docker compose down -v` unless you intend to erase the database.**

The first administrator is created from environment variables on first startup. Changing `ADMIN_PASSWORD` later does not reset an existing account; use Settings to change it.

### Multiple users

HAVEN scopes file and folder access to each signed-in user. The first bootstrapped account is an administrator; accounts created through the interim local CLI are regular users. Until the admin panel exists, create accounts from an interactive terminal with `docker compose exec api python -m app.cli create-user --username <username> --first-name <first-name> --last-name <last-name>`. The CLI prompts for a password without placing it in shell history. See [FUTURE_PLANS.md](FUTURE_PLANS.md) for the planned admin panel.

### Internet profile

The standalone Internet profile uses Caddy for TLS and same-origin routing. Review [docs/deployment.md](docs/deployment.md), set a real public `HAVEN_DOMAIN` in `.env`, and complete every backup, image, firewall, and authentication gate before publishing it. Start it with `docker compose -f docker-compose.yml -f compose.internet.yaml up --build -d`. Only Caddy publishes ports; the web app, API, and database remain on an internal Docker network.

To create a consistent encrypted local backup, install age, set its public recipient in AGE_RECIPIENT, then run ./infrastructure/scripts/backup.ps1. The script fails closed without encryption and removes its temporary plaintext artifacts. See docs/deployment.md for recovery guidance.

After Docker is running, check the required persistence path with `python infrastructure/scripts/verify_persistence.py`. It uploads a generated 100 MiB test file, restarts the API, verifies the same session and bytes survive, compares SHA-256 checksums, then removes its test object.

## Run backend checks

From `backend`, install development dependencies with `python -m pip install -r requirements-dev.txt`, then run `python -m pytest -q`.

The target reliability milestone is to upload a 100 MB file, restart the application, download it, and verify that its checksum matches the original. Build in small increments and report what was actually run; do not claim validation that was not performed.
