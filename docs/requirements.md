# HAVEN requirements

## Product goal

Provide a private, multi-user drive that keeps files on user-controlled hardware and can be run locally before any infrastructure purchase.

## MVP must have

- Sign-in for multiple isolated user accounts and protected file operations.
- Browse folders and file metadata.
- Create folders.
- Upload and download files.
- Delete to recoverable trash and restore.
- Persistent file bytes on local filesystem storage.
- PostgreSQL metadata for users, folders, and file records.
- Administrator and regular-user roles; the initial administrator can provision regular accounts locally until the admin panel is built.
- Local startup using Docker Compose.

## MVP reliability target

Upload a 100 MB file, restart the application, sign in again, download the file, and verify the downloaded checksum matches the original.

## Constraints

- Development and first run target: existing Windows 11 machine.
- No new hardware or paid infrastructure is required for the first milestone.
- Personal data stays local in the initial deployment.
- The Raspberry Pi's model and resources are unknown; Pi deployment is not a requirement yet.
- The application should keep file storage replaceable behind a storage interface.

## Later features

Secure remote access, sharing, mobile applications, version history, and AI-powered search are not MVP requirements. Reprioritize them explicitly before implementation. HAVEN remains independent of other projects and services.
