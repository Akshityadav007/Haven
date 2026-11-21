# HAVEN project guidance

## Product and user priorities

- HAVEN is the user's private home cloud storage product. Keep it distinct from Forge (development infrastructure) and ORION (AI assistant/intelligence layer); integrations can come later.
- Prioritize data ownership and local operation. The user wants working software before spending money on hardware or hosting.
- Do not add paid services, paid infrastructure, purchases, or recurring costs without explicit approval.
- The current development target is the user's Windows 11 machine. A Raspberry Pi may exist, but its exact model and capability have not been confirmed.

## Engineering direction

- Build incrementally as a simple modular monolith for a single user.
- Use Next.js, FastAPI, PostgreSQL with SQLAlchemy/Alembic, and local filesystem storage behind an abstraction. Add Redis/Dramatiq only when background jobs need them.
- Use opaque, server-managed sessions with HttpOnly cookies and Argon2id password hashes; do not store auth tokens in browser storage.
- Store file bytes in the storage backend, never in PostgreSQL. Store metadata and logical folder information in PostgreSQL.
- Prefer clear, maintainable code and secure defaults. Do not expose the service remotely without an explicit security design.
- Avoid distributed storage, Kubernetes, and microservices for the initial product.
- Preserve user data. Do not run destructive cleanup, overwrite user files, or change storage paths without checking the impact.
- Do not add or run tests unless the user asks to test or verify implementation. When asked, report the exact commands and outcomes.

## Collaboration

- Read the architecture, decisions, requirements, and deployment docs before changing foundational design.
- Keep these docs aligned with implemented behavior; distinguish decisions from proposals and mark unimplemented work clearly.
- Never claim a feature works or was tested unless that was verified.
