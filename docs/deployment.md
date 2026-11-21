# Local deployment direction

The initial deployment target is the user's Windows 11 development machine. Use Docker Compose for reproducible local services and persist database and file data outside ephemeral containers.

## Setup and start

Copy `.env.example` to `.env`, set a long URL-safe database password and a separate administrator password (at least 12 characters), then run `docker compose up --build`. Browse to `http://localhost:3000`; the API OpenAPI page is at `http://localhost:8000/docs`. Compose binds all ports to `127.0.0.1` so the services are not directly exposed to the LAN or internet.

The API applies Alembic migrations before it starts. PostgreSQL lives in the `postgres_data` Docker volume; uploaded objects live in `data/files`. `docker compose down` keeps both. Removing the database volume deletes metadata and sessions, and removing `data/files` deletes actual file contents.

Once Compose is running, `python infrastructure/scripts/verify_persistence.py` exercises the 100 MiB upload, API restart, session persistence, download, checksum comparison, and test-file cleanup acceptance path. It requires the development `httpx` package from `backend/requirements-dev.txt`.

## Local data

- Configure the storage root explicitly and ensure it is backed by a persistent volume or bind mount.
- Persist PostgreSQL data separately from the API container.
- Keep secrets in local environment configuration; commit only a sanitized example file if needed.
- Do not put personal files in cloud storage as part of local development.

## Before remote access

Remote access is a later milestone. Before enabling it, define the network exposure method, TLS, authentication and session protections, update process, backup plan, and restore procedure. Do not publish database ports or raw storage paths.

## Backup and restore

Run `./infrastructure/scripts/backup.ps1` from PowerShell. It stops API writes, creates a custom-format PostgreSQL dump, copies the local object directory and `.env`, writes SHA-256 checksums, then starts the API again. Store the destination away from the computer for protection against device loss. The backup contains credentials and private data; protect it accordingly.

For recovery, install Docker Desktop, put the backed-up `.env` in the project root, copy the backed-up `files` directory to `data/files`, start PostgreSQL with `docker compose up -d db`, copy `haven-db.dump` into the database container, and restore it with `pg_restore -U haven -d haven --clean --if-exists`. Then start the app. Rehearse restoration against an empty local instance before depending on the backup. A backup on the same disk is not protection against disk failure.

## Raspberry Pi

Pi deployment is not specified until the model, RAM, CPU architecture, and available storage are confirmed. Measure the working local stack first; then evaluate whether the Pi can host all services or only a lightweight supporting role.
