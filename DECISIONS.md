# HAVEN decisions

Decisions captured from the referenced project conversation. Revisit them when requirements change; record material changes here.

## D-001: Build and run locally before buying infrastructure

**Decision:** Develop and validate on the existing Windows 11 machine first. Delay hardware and hosting purchases until measured requirements justify them.

**Reason:** The user wants to see working software and validate it locally before investing money.

## D-002: Keep personal data at home

**Decision:** Local storage is the first data backend. Cloud compute used for development is distinct from storing personal files in the cloud; personal files should remain local in the initial phase.

## D-003: Keep HAVEN standalone

**Decision:** HAVEN is an independent private storage application. It has no dependency on or integration with other projects or services.

## D-004: Use a simple multi-user architecture

**Decision:** Start with Next.js, FastAPI, PostgreSQL, local filesystem storage, and Docker Compose. Support multiple isolated user accounts in one modular monolith; avoid Kubernetes, distributed storage, and microservices. Keep account creation restricted to local administration until the admin panel is implemented.

**Reason:** The user requires multiple HAVEN accounts while keeping the initial system simple and locally operated.

## D-005: Separate file bytes from metadata

**Decision:** Store metadata in PostgreSQL and file contents in the storage backend behind an abstraction.

## D-006: Defer Raspberry Pi deployment

**Decision:** Treat the Pi as an unconfirmed future option. Do not size or assign production responsibilities until its exact model and capabilities are identified.
