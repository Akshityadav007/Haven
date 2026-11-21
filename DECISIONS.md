# HAVEN decisions

Decisions captured from the referenced project conversation. Revisit them when requirements change; record material changes here.

## D-001: Build and run locally before buying infrastructure

**Decision:** Develop and validate on the existing Windows 11 machine first. Delay hardware and hosting purchases until measured requirements justify them.

**Reason:** The user wants to see working software and validate it locally before investing money.

## D-002: Keep personal data at home

**Decision:** Local storage is the first data backend. Cloud compute used for development is distinct from storing personal files in the cloud; personal files should remain local in the initial phase.

## D-003: Keep HAVEN separate from Forge and ORION

**Decision:** HAVEN is private storage; Forge is development infrastructure; ORION is the intelligence layer. They may integrate later but are not one combined initial system.

## D-004: Use a simple single-user architecture

**Decision:** Start with Next.js, FastAPI, PostgreSQL, local filesystem storage, and Docker Compose. Keep a modular monolith; avoid Kubernetes, distributed storage, and microservices.

## D-005: Separate file bytes from metadata

**Decision:** Store metadata in PostgreSQL and file contents in the storage backend behind an abstraction.

## D-006: Defer Raspberry Pi deployment

**Decision:** Treat the Pi as an unconfirmed future option. Do not size or assign production responsibilities until its exact model and capabilities are identified.
