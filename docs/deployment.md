# Local deployment direction

The initial deployment target is the user's Windows 11 development machine. Use Docker Compose for reproducible local services and persist database and file data outside ephemeral containers.

## Local production mode

The Compose web image builds the optimized Next.js production server and runs as a non-root user. The API runs as UID 10001 with a read-only container filesystem, dropped capabilities, and a writable persistent data mount. PostgreSQL is reachable only on the private Compose network; only the web and API ports are published, on loopback. Health checks gate startup.

The local HTTP profile is for this Windows machine only. It is not a LAN or internet deployment. Do not change the loopback bindings until a TLS, identity, firewall, backup, and update design has been reviewed.

## Setup and start

Copy `.env.example` to `.env`, set a long URL-safe database password and a separate administrator password (at least 12 characters), then run `docker compose up --build`. Browse to `http://localhost:3000`; the API OpenAPI page is at `http://localhost:8000/docs`. Compose binds all ports to `127.0.0.1` so the services are not directly exposed to the LAN or internet.

The API applies Alembic migrations before it starts. PostgreSQL lives in the `postgres_data` Docker volume; uploaded objects live in `data/files`. `docker compose down` keeps both. Removing the database volume deletes metadata and sessions, and removing `data/files` deletes actual file contents.

Once Compose is running, `python infrastructure/scripts/verify_persistence.py` exercises the 100 MiB upload, API restart, session persistence, download, checksum comparison, and test-file cleanup acceptance path. It requires the development `httpx` package from `backend/requirements-dev.txt`.

## Local data

- Configure the storage root explicitly and ensure it is backed by a persistent volume or bind mount.
- Persist PostgreSQL data separately from the API container.
- Keep secrets in local environment configuration; commit only a sanitized example file if needed.
- Do not put personal files in cloud storage as part of local development.

## Internet deployment

The coordinated Internet profile is maintained in the ORION Core Infrastructure repository under `deploy/internet/`. It adds a Caddy TLS gateway and same-origin API routing; the internet overlay removes Haven's API and web host port mappings, and PostgreSQL and raw file storage remain private. Set `COOKIE_SECURE=true` through the internet overlay so session cookies are only sent over HTTPS.

The profile is prepared but not cleared for public use until current container image HIGH/CRITICAL findings are resolved or explicitly reviewed, the existing Haven data has passed a verified backup/restore cutover, and the server firewall and authentication protections are confirmed. Do not publish database ports or raw storage paths. Forge and Haven should be reached only through the coordinated gateway, never by changing their individual ports to bind on all interfaces.

## Backup and restore

Install the age encryption utility, generate a recipient/identity pair with age-keygen, and store the private identity outside this computer (or in a separate secure vault). Set AGE_RECIPIENT to the public age1... value in the current PowerShell session. Run ./infrastructure/scripts/backup.ps1; it stops API writes only if the API was already running, creates a PostgreSQL dump and file/config manifest in temporary staging, encrypts the archive, removes the plaintext staging/archive, and restores the prior API running state. It fails before stopping services if age or a valid recipient is unavailable. Copy the resulting .zip.age file off this computer for device-loss protection. Keep the private age identity separate from every backup.

For recovery, decrypt with age --decrypt --identity <private-identity.txt> --output haven-backup.zip <backup.zip.age>, extract it to a protected staging directory, verify SHA256SUMS.txt, then follow the existing database/file restore steps against an isolated stack first. Do not extract private files into a shared or web-served directory. Rehearse restoration before relying on a backup. A backup on the same disk is not protection against disk failure.

## Raspberry Pi

Pi deployment is not specified until the model, RAM, CPU architecture, and available storage are confirmed. Measure the working local stack first; then evaluate whether the Pi can host all services or only a lightweight supporting role.
