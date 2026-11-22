# HAVEN roadmap

This roadmap reflects the project direction from the referenced planning conversation. It is a sequence, not a claim that any milestone is implemented.

## Current implementation status

The first code pass includes a FastAPI API, a Next.js web interface, PostgreSQL schema migration, local opaque-object storage, one-user bootstrap, session login, file/folder operations, trash/restore, search, dashboard counts, and a local backup script. The API suite covers login, CSRF, password rotation, upload/download, file moves, trash, and folder lifecycle using SQLite. The UI build and API tests passed. Docker images have now built and started; PostgreSQL migration and readiness passed. The 100 MiB upload/restart/session/checksum acceptance flow passed against the running Compose stack and cleaned up its generated object.

The full product specification remains broader than this first pass: audit activity presentation, session/device controls, file preview, richer category/date search, complete folder actions in the UI, and a rehearsed restore workflow still need follow-up work.

## Product fit and next step

HAVEN's purpose is a private, self-hosted cloud drive for documents and files used across the user's AI infrastructure. The current local milestone already provides private folder/file organization, upload/download, name search, recoverable deletion, persistent local file bytes, and PostgreSQL metadata. This is sufficient for the present storage goal; pause new feature development while using the drive and confirming real storage/recovery needs.

Direct machine access for AI systems (for example, scoped service tokens) is not implemented. The API currently uses the user's browser session. Add machine credentials and a least-privilege integration only when an AI client actually needs direct access; do not share the user's password with AI processes. Version history, mobile access, public sharing, and AI-powered document search remain unimplemented future work.
## 0. Establish the foundation

- Confirm the repository layout and local development workflow.
- Define API contracts, metadata schema, storage interface, and configuration.
- Keep local setup free of additional hardware and paid services.

## 1. Reliable local private drive

- Single-user authentication.
- File and folder listing, folder creation, upload, download, and recoverable delete/restore.
- PostgreSQL metadata and persistent local filesystem bytes.
- Basic browser file explorer.
- Acceptance target: upload a 100 MB file, restart the stack, download it, and compare its checksum with the original.

## 2. Local deployment hardening

- Measure resource use and validate backup/restore procedures.
- Confirm behavior on the user's existing machine; assess the Raspberry Pi only after its model, RAM, architecture, and storage are known.
- Keep all personal data local during this phase.

## 3. Secure remote access

- Design and review the access path before exposing anything outside the home network.
- Address TLS, identity/session security, updates, backup, and recovery.
- Avoid committing to a paid hosting or networking service without explicit approval.

## 4. Home infrastructure

- Consider dedicated hardware only after software works and measured usage demonstrates a need.
- Move storage to a NAS or home server through the storage abstraction, preserving data and verifying checksums.

## 5. Ecosystem integrations

- Consider controlled ORION access to selected files and APIs, with user-defined permissions.
- Consider Forge integration separately; HAVEN remains the data storage product.
- Sharing, mobile clients, version history, and AI search remain future scope until prioritized.
