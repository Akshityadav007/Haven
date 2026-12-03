from __future__ import annotations

import hashlib
import os
import re
import secrets
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Generator
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import DateTime, ForeignKey, Integer, String, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.rate_limit import FailedLoginLimiter


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    storage_root: Path = Path("/data")
    admin_username: str = "admin"
    admin_password: str = ""
    cookie_secure: bool = False
    session_days: int = 14
    max_upload_bytes: int = 2 * 1024 * 1024 * 1024
    frontend_origin: str = "http://localhost:3000"

settings = Settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
hasher = PasswordHasher()
login_limiter = FailedLoginLimiter()
SESSION_COOKIE = "haven_session"
CSRF_COOKIE = "haven_csrf"


class LocalFilesystemStorage:
    """Stores opaque objects outside the web root; logical names never become paths."""

    def __init__(self, root: Path):
        self.root = root.resolve()

    def upload_paths(self, object_id: str) -> tuple[Path, Path]:
        temporary = self.root / "temporary"
        final_dir = self.root / "objects" / object_id[:2]
        temporary.mkdir(parents=True, exist_ok=True)
        final_dir.mkdir(parents=True, exist_ok=True)
        return temporary, final_dir / object_id

    def object_path(self, storage_key: str) -> Path:
        path = (self.root / storage_key).resolve()
        if not path.is_relative_to(self.root):
            raise HTTPException(404, "Stored object not found")
        return path

    def remove(self, storage_key: str) -> None:
        self.object_path(storage_key).unlink(missing_ok=True)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="user", server_default="user")
    first_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class SessionRecord(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Folder(Base):
    __tablename__ = "folders"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("folders.id", ondelete="CASCADE"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)


class StoredFile(Base):
    __tablename__ = "files"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    folder_id: Mapped[str | None] = mapped_column(ForeignKey("folders.id", ondelete="SET NULL"), nullable=True, index=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(80), unique=True)
    mime_type: Mapped[str] = mapped_column(String(255), default="application/octet-stream")
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(80))
    resource_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "Sign in required")
    record = db.scalar(select(SessionRecord).where(SessionRecord.token_hash == token_digest(token), SessionRecord.revoked_at.is_(None)))
    now = datetime.now(timezone.utc)
    if not record or record.expires_at.replace(tzinfo=timezone.utc) <= now:
        raise HTTPException(401, "Session expired")
    user = db.get(User, record.user_id)
    if not user:
        raise HTTPException(401, "Invalid session")
    return user


def csrf_guard(request: Request, x_csrf_token: str | None = Header(default=None)) -> None:
    cookie = request.cookies.get(CSRF_COOKIE)
    if not cookie or not x_csrf_token or not secrets.compare_digest(cookie, x_csrf_token):
        raise HTTPException(403, "CSRF token missing or invalid")


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class FolderBody(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    parent_id: str | None = None


class RenameBody(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class PasswordChangeBody(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=12, max_length=256)


class FilePatchBody(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    folder_id: str | None = None


class FolderPatchBody(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    parent_id: str | None = None


def safe_name(value: str) -> str:
    value = value.replace("\\", "/").split("/")[-1].strip()
    value = re.sub(r"[\x00-\x1f<>:\"|?*]", "_", value).strip(" .")
    if not value or value in {".", ".."}:
        raise HTTPException(400, "Invalid name")
    return value[:255]


def ensure_folder_name_available(db: Session, user: User, parent_id: str | None, name: str, exclude_id: str | None = None) -> None:
    stmt = select(Folder.id).where(
        Folder.user_id == user.id,
        Folder.parent_id == parent_id,
        Folder.deleted_at.is_(None),
        func.lower(Folder.name) == name.lower(),
    )
    if exclude_id:
        stmt = stmt.where(Folder.id != exclude_id)
    if db.scalar(stmt.limit(1)):
        raise HTTPException(409, "A folder with that name already exists here")


def owned_folder(db: Session, user: User, folder_id: str | None, include_deleted: bool = False) -> Folder | None:
    if not folder_id:
        return None
    folder = db.get(Folder, folder_id)
    if not folder or folder.user_id != user.id or (folder.deleted_at and not include_deleted):
        raise HTTPException(404, "Folder not found")
    return folder


def file_dict(item: StoredFile) -> dict:
    return {"id": item.id, "name": item.original_filename, "folder_id": item.folder_id, "mime_type": item.mime_type,
            "size_bytes": item.size_bytes, "sha256": item.sha256, "created_at": item.created_at.isoformat(),
            "deleted_at": item.deleted_at.isoformat() if item.deleted_at else None}


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.storage_root.mkdir(parents=True, exist_ok=True)
    (settings.storage_root / "objects").mkdir(exist_ok=True)
    (settings.storage_root / "temporary").mkdir(exist_ok=True)
    # Starlette's multipart parser uses tempfile's selected directory when an
    # upload rolls past its in-memory spool threshold. Pin it to persistent
    # storage so large uploads do not fill the container's small /tmp tmpfs.
    tempfile.tempdir = str((settings.storage_root / "temporary").resolve())
    # Schema is managed by Alembic at container startup.
    if settings.admin_password:
        with SessionLocal() as db:
            if not db.scalar(select(User).where(User.username == settings.admin_username)):
                db.add(User(
                    username=settings.admin_username,
                    password_hash=hasher.hash(settings.admin_password),
                    role="admin",
                    first_name="Admins",
                ))
                db.commit()
    yield


app = FastAPI(title="HAVEN API", version="0.1.0", description="Local-first personal file storage", lifespan=lifespan)
allowed_frontend_origins = {settings.frontend_origin.rstrip("/")}
local_frontend_origins = {"http://localhost:3000", "http://127.0.0.1:3000"}
if allowed_frontend_origins & local_frontend_origins:
    allowed_frontend_origins.update(local_frontend_origins)
app.add_middleware(CORSMiddleware, allow_origins=sorted(allowed_frontend_origins), allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-CSRF-Token"])


@app.get("/api/v1/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/v1/health/ready")
def ready(db: Session = Depends(get_db)) -> dict:
    db.execute(select(1))
    return {"status": "ready"}


@app.post("/api/v1/auth/login")
def login(body: LoginBody, response: Response, request: Request, db: Session = Depends(get_db)) -> dict:
    client = request.client.host if request.client else "unknown"
    if login_limiter.is_limited(client):
        raise HTTPException(429, "Too many sign-in attempts. Try again in 15 minutes.", headers={"Retry-After": "900"})
    user = db.scalar(select(User).where(User.username == body.username))
    if not user:
        hasher.hash(secrets.token_urlsafe(24))
        login_limiter.record_failure(client)
        raise HTTPException(401, "Invalid username or password")
    try:
        hasher.verify(user.password_hash, body.password)
    except VerifyMismatchError:
        login_limiter.record_failure(client)
        raise HTTPException(401, "Invalid username or password")
    login_limiter.clear(client)
    token, csrf = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
    db.add(SessionRecord(user_id=user.id, token_hash=token_digest(token), expires_at=datetime.now(timezone.utc) + timedelta(days=settings.session_days)))
    db.add(AuditEvent(user_id=user.id, action="login"))
    db.commit()
    common = {"secure": settings.cookie_secure, "samesite": "strict", "path": "/"}
    response.set_cookie(SESSION_COOKIE, token, httponly=True, max_age=settings.session_days * 86400, **common)
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, max_age=settings.session_days * 86400, **common)
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "first_name": user.first_name,
        "last_name": user.last_name,
    }


@app.post("/api/v1/auth/logout", dependencies=[Depends(csrf_guard)])
def logout(request: Request, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        record = db.scalar(select(SessionRecord).where(SessionRecord.token_hash == token_digest(token)))
        if record:
            record.revoked_at = datetime.now(timezone.utc)
            db.add(AuditEvent(user_id=user.id, action="logout"))
            db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/v1/auth/me")
def me(user: User = Depends(current_user)) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "first_name": user.first_name,
        "last_name": user.last_name,
    }


@app.post("/api/v1/auth/change-password", dependencies=[Depends(csrf_guard)])
def change_password(body: PasswordChangeBody, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    old, new = body.current_password, body.new_password
    try:
        hasher.verify(user.password_hash, old)
    except VerifyMismatchError:
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hasher.hash(new)
    db.query(SessionRecord).filter(SessionRecord.user_id == user.id).update({SessionRecord.revoked_at: datetime.now(timezone.utc)})
    db.commit()
    return {"ok": True, "message": "Password changed; sign in again"}


@app.get("/api/v1/folders")
def list_folders(parent_id: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    owned_folder(db, user, parent_id)
    rows = db.scalars(select(Folder).where(Folder.user_id == user.id, Folder.parent_id == parent_id, Folder.deleted_at.is_(None)).order_by(Folder.name)).all()
    return [{"id": f.id, "name": f.name, "parent_id": f.parent_id, "created_at": f.created_at.isoformat()} for f in rows]


@app.get("/api/v1/folders/tree")
def folder_tree(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Folder).where(Folder.user_id == user.id, Folder.deleted_at.is_(None)).order_by(Folder.name)).all()
    return [{"id": f.id, "name": f.name, "parent_id": f.parent_id} for f in rows]


@app.post("/api/v1/folders", dependencies=[Depends(csrf_guard)])
def create_folder(body: FolderBody, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    owned_folder(db, user, body.parent_id)
    name = safe_name(body.name)
    ensure_folder_name_available(db, user, body.parent_id, name)
    folder = Folder(user_id=user.id, parent_id=body.parent_id, name=name)
    db.add(folder); db.flush(); db.add(AuditEvent(user_id=user.id, action="folder.create", resource_id=folder.id)); db.commit()
    return {"id": folder.id, "name": folder.name, "parent_id": folder.parent_id}


@app.patch("/api/v1/folders/{folder_id}", dependencies=[Depends(csrf_guard)])
def rename_folder(folder_id: str, body: FolderPatchBody, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    folder = owned_folder(db, user, folder_id)
    next_name = safe_name(body.name) if body.name is not None else folder.name
    next_parent_id = body.parent_id if "parent_id" in body.model_fields_set else folder.parent_id
    if "parent_id" in body.model_fields_set:
        target = owned_folder(db, user, next_parent_id)
        cursor = target
        while cursor:
            if cursor.id == folder.id: raise HTTPException(400, "A folder cannot be moved inside itself")
            cursor = db.get(Folder, cursor.parent_id) if cursor.parent_id else None
    ensure_folder_name_available(db, user, next_parent_id, next_name, exclude_id=folder.id)
    folder.name = next_name
    folder.parent_id = next_parent_id
    db.commit()
    return {"id": folder.id, "name": folder.name, "parent_id": folder.parent_id}


@app.delete("/api/v1/folders/{folder_id}", dependencies=[Depends(csrf_guard)])
def delete_folder(folder_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    folder = owned_folder(db, user, folder_id); folder.deleted_at = datetime.now(timezone.utc)
    stamp = folder.deleted_at
    subtree = [folder]
    for parent in subtree:
        children = db.scalars(select(Folder).where(Folder.parent_id == parent.id, Folder.user_id == user.id, Folder.deleted_at.is_(None))).all()
        for child in children: child.deleted_at = stamp
        subtree.extend(children)
    ids = [item.id for item in subtree]
    for item in db.scalars(select(StoredFile).where(StoredFile.folder_id.in_(ids), StoredFile.user_id == user.id, StoredFile.deleted_at.is_(None))).all(): item.deleted_at = stamp
    db.commit(); return {"ok": True}


@app.post("/api/v1/folders/{folder_id}/restore", dependencies=[Depends(csrf_guard)])
def restore_folder(folder_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    folder = owned_folder(db, user, folder_id, include_deleted=True)
    if not folder.deleted_at: raise HTTPException(409, "Folder is not deleted")
    deleted = folder.deleted_at; folder.deleted_at = None
    subtree = [folder]
    for parent in subtree:
        children = db.scalars(select(Folder).where(Folder.parent_id == parent.id, Folder.user_id == user.id, Folder.deleted_at == deleted)).all()
        for child in children: child.deleted_at = None
        subtree.extend(children)
    ids = [item.id for item in subtree]
    for item in db.scalars(select(StoredFile).where(StoredFile.folder_id.in_(ids), StoredFile.user_id == user.id, StoredFile.deleted_at == deleted)).all(): item.deleted_at = None
    db.commit(); return {"ok": True}


@app.get("/api/v1/files")
def list_files(folder_id: str | None = None, q: str | None = None, sort: str = "name", user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    owned_folder(db, user, folder_id)
    stmt = select(StoredFile).where(StoredFile.user_id == user.id, StoredFile.folder_id == folder_id, StoredFile.deleted_at.is_(None))
    if q: stmt = stmt.where(StoredFile.original_filename.ilike(f"%{q[:120]}%"))
    stmt = stmt.order_by(StoredFile.created_at.desc() if sort == "recent" else StoredFile.original_filename.asc())
    files = db.scalars(stmt.limit(500)).all()
    return {"folders": list_folders(folder_id, user, db), "files": [file_dict(f) for f in files]}


@app.post("/api/v1/files/upload", dependencies=[Depends(csrf_guard)])
async def upload_file(file: UploadFile = File(...), folder_id: str | None = Form(default=None), user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    folder = owned_folder(db, user, folder_id)
    name = safe_name(file.filename or "upload")
    object_id = uuid4().hex
    storage = LocalFilesystemStorage(settings.storage_root)
    temp_dir, final_path = storage.upload_paths(object_id)
    fd, temp_name = tempfile.mkstemp(prefix="upload-", dir=temp_dir); digest = hashlib.sha256(); size = 0
    try:
        with os.fdopen(fd, "wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > settings.max_upload_bytes: raise HTTPException(413, "File exceeds configured upload limit")
                digest.update(chunk); out.write(chunk)
            out.flush(); os.fsync(out.fileno())
        os.replace(temp_name, final_path)
        import mimetypes
        detected_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        row = StoredFile(user_id=user.id, folder_id=folder.id if folder else None, original_filename=name,
                         storage_key=f"objects/{object_id[:2]}/{object_id}", mime_type=detected_type, size_bytes=size, sha256=digest.hexdigest())
        db.add(row); db.flush(); db.add(AuditEvent(user_id=user.id, action="file.upload", resource_id=row.id)); db.commit()
        return file_dict(row)
    except Exception:
        Path(temp_name).unlink(missing_ok=True)
        final_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()


@app.get("/api/v1/files/{file_id}")
def get_file(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(StoredFile, file_id)
    if not row or row.user_id != user.id or row.deleted_at: raise HTTPException(404, "File not found")
    return file_dict(row)


@app.get("/api/v1/files/{file_id}/download")
def download_file(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> FileResponse:
    row = db.get(StoredFile, file_id)
    if not row or row.user_id != user.id or row.deleted_at: raise HTTPException(404, "File not found")
    path = LocalFilesystemStorage(settings.storage_root).object_path(row.storage_key)
    if not path.is_file(): raise HTTPException(404, "Stored file is missing")
    return FileResponse(path, media_type=row.mime_type, filename=row.original_filename)


@app.patch("/api/v1/files/{file_id}", dependencies=[Depends(csrf_guard)])
def rename_file(file_id: str, body: FilePatchBody, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(StoredFile, file_id)
    if not row or row.user_id != user.id or row.deleted_at: raise HTTPException(404, "File not found")
    if body.name is not None: row.original_filename = safe_name(body.name)
    if "folder_id" in body.model_fields_set: owned_folder(db, user, body.folder_id); row.folder_id = body.folder_id
    db.commit(); return file_dict(row)


@app.delete("/api/v1/files/{file_id}", dependencies=[Depends(csrf_guard)])
def trash_file(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(StoredFile, file_id)
    if not row or row.user_id != user.id or row.deleted_at: raise HTTPException(404, "File not found")
    row.deleted_at = datetime.now(timezone.utc); db.add(AuditEvent(user_id=user.id, action="file.trash", resource_id=row.id)); db.commit(); return {"ok": True}


@app.post("/api/v1/files/{file_id}/restore", dependencies=[Depends(csrf_guard)])
def restore_file(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(StoredFile, file_id)
    if not row or row.user_id != user.id or not row.deleted_at: raise HTTPException(404, "Deleted file not found")
    row.deleted_at = None; db.commit(); return file_dict(row)


@app.delete("/api/v1/files/{file_id}/permanent", dependencies=[Depends(csrf_guard)])
def permanently_delete_file(file_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    row = db.get(StoredFile, file_id)
    if not row or row.user_id != user.id or not row.deleted_at: raise HTTPException(404, "Deleted file not found")
    LocalFilesystemStorage(settings.storage_root).remove(row.storage_key)
    db.add(AuditEvent(user_id=user.id, action="file.delete_permanent", resource_id=row.id)); db.delete(row); db.commit(); return {"ok": True}


@app.get("/api/v1/trash")
def list_trash(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(StoredFile).where(StoredFile.user_id == user.id, StoredFile.deleted_at.is_not(None)).order_by(StoredFile.deleted_at.desc())).all()
    folders = db.scalars(select(Folder).where(Folder.user_id == user.id, Folder.deleted_at.is_not(None)).order_by(Folder.deleted_at.desc())).all()
    deleted_ids = {f.id for f in folders}
    roots = [f for f in folders if f.parent_id not in deleted_ids]
    return {"files": [file_dict(f) for f in rows], "folders": [{"id": f.id, "name": f.name, "deleted_at": f.deleted_at.isoformat()} for f in roots]}


@app.delete("/api/v1/trash", dependencies=[Depends(csrf_guard)])
def empty_trash(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.scalars(select(StoredFile).where(StoredFile.user_id == user.id, StoredFile.deleted_at.is_not(None))).all()
    for row in rows:
        LocalFilesystemStorage(settings.storage_root).remove(row.storage_key)
        db.delete(row)
    folders = db.scalars(select(Folder).where(Folder.user_id == user.id, Folder.deleted_at.is_not(None))).all()
    for folder in folders: db.delete(folder)
    db.commit(); return {"ok": True, "deleted_files": len(rows)}


@app.get("/api/v1/search")
def search(q: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    term = q.strip()[:120]
    if not term: return []
    files = db.scalars(select(StoredFile).where(StoredFile.user_id == user.id, StoredFile.deleted_at.is_(None), StoredFile.original_filename.ilike(f"%{term}%")).limit(100)).all()
    folders = db.scalars(select(Folder).where(Folder.user_id == user.id, Folder.deleted_at.is_(None), Folder.name.ilike(f"%{term}%")).limit(100)).all()
    return [{"kind": "file", **file_dict(f)} for f in files] + [{"kind": "folder", "id": f.id, "name": f.name, "parent_id": f.parent_id} for f in folders]


@app.get("/api/v1/dashboard/stats")
def dashboard_stats(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    active = select(StoredFile).where(StoredFile.user_id == user.id, StoredFile.deleted_at.is_(None)).subquery()
    files = db.scalars(select(StoredFile).where(StoredFile.user_id == user.id, StoredFile.deleted_at.is_(None)).order_by(StoredFile.created_at.desc()).limit(8)).all()
    used = db.scalar(select(func.coalesce(func.sum(active.c.size_bytes), 0))) or 0
    count = db.scalar(select(func.count()).select_from(active)) or 0
    folder_count = db.scalar(select(func.count()).select_from(Folder).where(Folder.user_id == user.id, Folder.deleted_at.is_(None))) or 0
    return {"used_bytes": used, "file_count": count, "folder_count": folder_count, "recent_files": [file_dict(f) for f in files]}


@app.get("/api/v1/settings")
def get_settings(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    used = db.scalar(select(func.coalesce(func.sum(StoredFile.size_bytes), 0)).where(StoredFile.user_id == user.id, StoredFile.deleted_at.is_(None))) or 0
    return {"username": user.username, "storage_used_bytes": used, "upload_limit_bytes": settings.max_upload_bytes, "version": app.version}
