# HAVEN architecture

## Purpose

HAVEN is a private, single-user file drive. It should first work on the user's existing Windows 11 machine, with data stored on a persistent local disk. Later it may move to a home server or NAS without rewriting application logic.

## First deployment shape

```text
Browser
  └── Next.js web app
        └── FastAPI modular monolith
              ├── PostgreSQL: users, folders, file metadata, trash state
              ├── Storage interface: file bytes on local filesystem
              └── Redis + Dramatiq: optional background jobs, when needed
```

Docker Compose coordinates local development services. Begin with only the services needed for the first vertical slice; Redis and a job worker are not prerequisites for basic file operations.

## Boundaries and data

- The API owns authentication, authorization, metadata, folder operations, and file lifecycle.
- The storage interface owns writing, reading, and removing file bytes. A local filesystem implementation is the first backend; future backends must preserve the interface.
- PostgreSQL stores metadata, not file contents. File records should refer to an opaque storage key, not expose arbitrary filesystem paths to clients.
- Uploads should be streamed or handled in bounded chunks so memory use does not scale with file size.
- A delete operation should move an item to recoverable trash in the MVP. Permanent deletion is a separate operation.
- The initial product is single-user, but authorization checks should still be explicit at API boundaries.

## Security and reliability

- Keep secrets out of source control; use local environment configuration and provide safe example values only.
- Do not expose the API, database, or storage directory to the public internet as part of local development.
- Validate names and paths and prevent traversal outside the configured storage root.
- Keep file data durable across container restarts by using a named or bind-mounted persistent volume.
- Make metadata and file operations resilient to partial failure; document consistency behavior before implementing complex recovery.
- Remote access requires a separate design covering TLS, authentication/session handling, exposure, backups, and recovery.

## Deliberate scope limits

No microservices, Kubernetes, distributed storage, public sharing, mobile client, or ORION indexing in the initial milestone. Integrations with Forge or ORION must use explicit APIs and can be planned after the reliable local drive milestone.
