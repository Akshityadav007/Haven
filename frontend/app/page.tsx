"use client";

import { ChangeEvent, FormEvent, useCallback, useEffect, useMemo, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
type Folder = { id: string; name: string; parent_id?: string | null };
type Item = { id: string; name: string; folder_id?: string | null; size_bytes?: number; mime_type?: string; created_at?: string; deleted_at?: string };
type Entry = { folders: Folder[]; files: Item[] };
type User = { id: string; username: string };
type ActionDialog = {
  kind: "text" | "confirm";
  title: string;
  message?: string;
  value: string;
  submitLabel: string;
  danger?: boolean;
  onSubmit: (value: string) => Promise<unknown> | unknown;
};

function prettySize(bytes = 0) {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"]; let value = bytes / 1024; let i = 0;
  while (value >= 1024 && i < units.length - 1) { value /= 1024; i++; }
  return `${value.toFixed(value >= 10 ? 0 : 1)} ${units[i]}`;
}
function icon(mime = "") { return mime.startsWith("image/") ? "▧" : mime.startsWith("video/") ? "▷" : mime.includes("pdf") ? "▤" : mime.startsWith("audio/") ? "♫" : "▤"; }
function TrashCanIcon() {
  return <svg className="trash-can-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true" focusable="false"><path d="M3.5 5.5h13M8 5.5V3.7h4v1.8m3.1 0-.8 11H5.7l-.8-11m3.6 3.1v4.7m3-4.7v4.7" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

export default function Home() {
  const [user, setUser] = useState<User | null>(null);
  const [username, setUsername] = useState(""); const [password, setPassword] = useState("");
  const [view, setView] = useState("drive"); const [folderId, setFolderId] = useState<string | null>(null);
  const [path, setPath] = useState<Folder[]>([]); const [entry, setEntry] = useState<Entry>({ folders: [], files: [] });
  const [allFolders, setAllFolders] = useState<Folder[]>([]);
  const [movingFolderId, setMovingFolderId] = useState<string | null>(null);
  const [trash, setTrash] = useState<Entry>({ folders: [], files: [] }); const [stats, setStats] = useState({ used_bytes: 0, file_count: 0, folder_count: 0, recent_files: [] as Item[] });
  const [query, setQuery] = useState(""); const [searchResults, setSearchResults] = useState<(Item & { kind: string })[]>([]);
  const [error, setError] = useState(""); const [notice, setNotice] = useState(""); const [busy, setBusy] = useState(false); const [layout, setLayout] = useState("grid");
  const [dialog, setDialog] = useState<ActionDialog | null>(null);

  const request = useCallback(async (url: string, init: RequestInit = {}) => {
    const csrf = document.cookie.split("; ").find(x => x.startsWith("haven_csrf="))?.split("=")[1];
    const headers = new Headers(init.headers); if (csrf) headers.set("X-CSRF-Token", decodeURIComponent(csrf));
    if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
    const res = await fetch(`${API}${url}`, { ...init, headers, credentials: "include" });
    if (!res.ok) { const data = await res.json().catch(() => ({})); throw new Error(data.detail || `Request failed (${res.status})`); }
    return res.status === 204 ? null : res.json();
  }, []);

  const load = useCallback(async (dest = folderId) => {
    if (!user) return;
    try {
      setError("");
      const [listing, dashboard, bin, tree] = await Promise.all([
        request(dest ? `/api/v1/files?folder_id=${encodeURIComponent(dest)}` : "/api/v1/files"), request("/api/v1/dashboard/stats"), request("/api/v1/trash"), request("/api/v1/folders/tree")
      ]);
      setEntry(listing); setStats(dashboard); setTrash(bin); setAllFolders(tree);
    } catch (e) { if (e instanceof Error && e.message.includes("Session")) setUser(null); else setError(e instanceof Error ? e.message : "Could not load your files"); }
  }, [folderId, request, user]);

  useEffect(() => { request("/api/v1/auth/me").then(setUser).catch(() => setUser(null)); }, [request]);
  useEffect(() => { if (user) load(); }, [user, load]);
  useEffect(() => {
    if (!query.trim()) { setSearchResults([]); return; }
    const timer = setTimeout(() => request(`/api/v1/search?q=${encodeURIComponent(query)}`).then(setSearchResults).catch(e => setError(e.message)), 250);
    return () => clearTimeout(timer);
  }, [query, request]);

  async function signIn(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try { const u = await request("/api/v1/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }); setUser(u); setPassword(""); }
    catch (e) { setError(e instanceof Error ? e.message : "Unable to sign in"); } finally { setBusy(false); }
  }
  async function logout() { try { await request("/api/v1/auth/logout", { method: "POST" }); } finally { setUser(null); setView("drive"); } }
  async function refresh() { await load(); }
  async function createFolder() {
    setDialog({ kind: "text", title: "Create a folder", message: "Choose a name for your new folder.", value: "", submitLabel: "Create folder", onSubmit: name => act(() => request("/api/v1/folders", { method: "POST", body: JSON.stringify({ name, parent_id: folderId }) }), "Folder created") });
  }
  function renameFolder(folder: Item) {
    setDialog({ kind: "text", title: "Rename folder", message: "Enter a new folder name.", value: folder.name, submitLabel: "Save name", onSubmit: name => act(() => request(`/api/v1/folders/${folder.id}`, { method: "PATCH", body: JSON.stringify({ name }) }), "Folder renamed") });
  }
  function moveFolderToTrash(folder: Item) {
    setDialog({ kind: "confirm", title: "Move folder to Trash?", message: `“${folder.name}” and its contents will move to Trash, where they can be restored.`, value: "", submitLabel: "Move to Trash", danger: true, onSubmit: () => act(() => request(`/api/v1/folders/${folder.id}`, { method: "DELETE" }), "Folder moved to trash") });
  }
  function renameFile(file: Item) {
    setDialog({ kind: "text", title: "Rename file", message: "Enter a new file name.", value: file.name, submitLabel: "Save name", onSubmit: name => act(() => request(`/api/v1/files/${file.id}`, { method: "PATCH", body: JSON.stringify({ name }) }), "File renamed") });
  }
  function permanentlyDelete(file: Item) {
    setDialog({ kind: "confirm", title: "Delete this file permanently?", message: `“${file.name}” will be removed from storage. This cannot be undone.`, value: "", submitLabel: "Delete permanently", danger: true, onSubmit: () => act(() => request(`/api/v1/files/${file.id}/permanent`, { method: "DELETE" }), "File permanently deleted") });
  }
  async function submitDialog(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const current = dialog;
    if (!current || (current.kind === "text" && !current.value.trim())) return;
    await current.onSubmit(current.value.trim());
    setDialog(null);
  }
  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files || []); if (!files.length) return;
    setBusy(true); setNotice(`Uploading ${files.length} file${files.length > 1 ? "s" : ""}…`);
    try {
      for (const file of files) { const data = new FormData(); data.append("file", file); if (folderId) data.append("folder_id", folderId); await request("/api/v1/files/upload", { method: "POST", body: data }); }
      setNotice("Upload complete"); await refresh();
    } catch (e) { setError((e as Error).message); setNotice(""); } finally { setBusy(false); event.target.value = ""; }
  }
  async function act(action: () => Promise<unknown>, message: string) { try { await action(); setNotice(message); await refresh(); } catch (e) { setError((e as Error).message); } }
  async function openFolder(folder: Folder) {
    const chain = [folder]; let parentId = folder.parent_id;
    while (parentId) { const parent = allFolders.find(candidate => candidate.id === parentId); if (!parent) break; chain.unshift(parent); parentId = parent.parent_id; }
    setPath(chain); setFolderId(folder.id); setView("drive");
  }
  async function download(file: Item) {
    try { const res = await fetch(`${API}/api/v1/files/${file.id}/download`, { credentials: "include" }); if (!res.ok) throw new Error("Download failed"); const blob = await res.blob(); const url = URL.createObjectURL(blob); const a = document.createElement("a"); a.href = url; a.download = file.name; a.click(); URL.revokeObjectURL(url); }
    catch (e) { setError((e as Error).message); }
  }
  function navigateHome() { setFolderId(null); setPath([]); setView("drive"); }
  function navigateCrumb(index: number) { const next = path.slice(0, index + 1); setPath(next); setFolderId(next.at(-1)?.id || null); }

  const recentFiles = useMemo(() => stats.recent_files || [], [stats]);
  if (!user) return <main className="login-shell"><div className="login-card"><div className="brand-mark">H</div><p className="eyebrow">YOUR PRIVATE DRIVE</p><h1>Welcome to HAVEN</h1><p className="muted">A calm, private place for everything you keep.</p><form onSubmit={signIn} className="login-form"><label>Username<input autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} required /></label><label>Password<input autoComplete="current-password" type="password" value={password} onChange={e => setPassword(e.target.value)} required /></label>{error && <p className="error">{error}</p>}<button className="primary full" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button></form><p className="login-foot">Private by design · Stored on your device</p></div></main>;

  const nav = [{ id: "drive", label: "My drive", icon: "⌂" }, { id: "recent", label: "Recent", icon: "◷" }, { id: "trash", label: "Trash", icon: <TrashCanIcon /> }, { id: "settings", label: "Settings", icon: "⚙" }];
  const shownFiles = view === "recent" ? recentFiles : entry.files;
  return <div className="app-shell">
    <aside className="sidebar"><button className="brand" onClick={navigateHome}><span className="brand-mark small">H</span><span>HAVEN<small>PERSONAL CLOUD</small></span></button><button className="new-button" onClick={createFolder}><span>＋</span> New folder</button>
      <nav>{nav.map(n => <button key={n.id} className={`nav-item ${view === n.id ? "active" : ""}`} onClick={() => { setView(n.id); setQuery(""); }}><span>{n.icon}</span>{n.label}{n.id === "trash" && trash.files.length > 0 && <small>{trash.files.length}</small>}</button>)}</nav>
      <div className="side-bottom"><div className="storage-label"><span>Storage used</span><b>{prettySize(stats.used_bytes)}</b></div><p className="muted tiny">Your files stay on your own storage.</p><button className="profile" onClick={() => setView("settings")}><span className="avatar">{user.username[0].toUpperCase()}</span><span>{user.username}<small>Personal account</small></span><span className="more">···</span></button></div>
    </aside>
    <main className="main-area"><header className="topbar"><div className="mobile-brand"><span className="brand-mark small">H</span> HAVEN</div><div className="searchbox"><span>⌕</span><input placeholder="Search files and folders" value={query} onChange={e => setQuery(e.target.value)} /><kbd>⌘ K</kbd></div><div className="top-actions"><button className="icon-button" title="Help">?</button><button className="avatar" onClick={logout} title="Sign out">{user.username[0].toUpperCase()}</button></div></header>
      <div className="content">
        {error && <div className="alert"><span>{error}</span><button onClick={() => setError("")}>×</button></div>}{notice && <div className="notice"><span>{notice}</span><button onClick={() => setNotice("")}>×</button></div>}
        {query.trim() ? <><div className="page-heading"><div><p className="eyebrow">SEARCH</p><h1>Results for “{query}”</h1></div></div><ItemTable files={searchResults.filter(x => x.kind === "file")} folders={searchResults.filter(x => x.kind === "folder")} destinationFolders={allFolders} layout={layout} onFolder={f => openFolder(f as Folder)} onDownload={download} onTrash={f => act(() => request(`/api/v1/files/${f.id}`, { method: "DELETE" }), "Moved to trash")} onRename={renameFile} onMove={(f, target) => act(() => request(`/api/v1/files/${f.id}`, { method: "PATCH", body: JSON.stringify({ folder_id: target }) }), "File moved")} /></>
        : view === "settings" ? <><div className="page-heading"><div><p className="eyebrow">PREFERENCES</p><h1>Settings</h1><p className="muted">Manage your account and local storage.</p></div></div><div className="settings-card"><h2>Account</h2><div className="setting-row"><span><b>Username</b><small>Your personal HAVEN account</small></span><strong>{user.username}</strong></div><PasswordForm request={request} onDone={message => { setUser(null); setError(message); }} onError={setError} /><div className="setting-row"><span><b>Storage used</b><small>Current files on this drive</small></span><strong>{prettySize(stats.used_bytes)}</strong></div><div className="setting-row"><span><b>Application</b><small>HAVEN local drive</small></span><strong>Version 0.1.0</strong></div><button className="secondary" onClick={logout}>Sign out</button></div></>
        : view === "trash" ? <><div className="page-heading"><div><p className="eyebrow">YOUR DRIVE</p><h1>Trash</h1><p className="muted">Deleted files are kept here until you remove them permanently.</p></div>{(trash.files.length > 0 || trash.folders.length > 0) && <button className="secondary danger-text" onClick={() => setDialog({ kind: "confirm", title: "Empty Trash?", message: "Every file and folder in Trash will be permanently removed. This cannot be undone.", value: "", submitLabel: "Empty Trash", danger: true, onSubmit: () => act(() => request("/api/v1/trash", { method: "DELETE" }), "Trash emptied") })}>Empty trash</button>}</div><ItemTable files={trash.files} folders={trash.folders} layout="list" trashMode onFolder={f => act(() => request(`/api/v1/folders/${f.id}/restore`, { method: "POST" }), "Folder restored")} onDownload={download} onTrash={f => act(() => request(`/api/v1/files/${f.id}/restore`, { method: "POST" }), "File restored")} onPermanent={permanentlyDelete} /></>
        : <><div className="page-heading"><div><p className="eyebrow">YOUR DRIVE</p><h1>{view === "recent" ? "Recent files" : "My drive"}</h1><p className="muted">Everything you keep, right where it belongs.</p></div><div className="heading-actions"><label className="primary upload-button">{busy ? "Uploading…" : "↑ Upload files"}<input type="file" multiple onChange={upload} disabled={busy} /></label><button className="square-button" onClick={createFolder} title="Create folder">＋</button></div></div>
          {view === "drive" && <div className="breadcrumbs"><button onClick={navigateHome}>My drive</button>{path.map((p, i) => <span key={p.id}><i>›</i><button onClick={() => navigateCrumb(i)}>{p.name}</button></span>)}</div>}
          {view === "drive" && folderId === null && stats.file_count === 0 && stats.folder_count === 0 && <section className="welcome-card"><div><p className="eyebrow">A LITTLE ROOM TO BREATHE</p><h2>Your files, in their place.</h2><p>Drop in your first file or make a folder to get started.</p><label className="light-button">↑ Upload a file<input type="file" multiple onChange={upload} disabled={busy} /></label></div><div className="welcome-art"><span className="art-sun"/><span className="art-folder">▰</span><span className="art-leaf">⌁</span></div></section>}
          {view === "drive" && folderId === null && <div className="overview-strip"><div><b>{stats.file_count}</b><span>Files</span></div><div><b>{stats.folder_count}</b><span>Folders</span></div><div><b>{prettySize(stats.used_bytes)}</b><span>Storage used</span></div></div>}
          <section className="files-section"><div className="section-heading"><div><h2>{view === "recent" ? "Recently added" : folderId ? path.at(-1)?.name : "Your files"}</h2><span className="count">{entry.folders.length + shownFiles.length}</span></div><div className="view-toggle"><button className={layout === "grid" ? "selected" : ""} onClick={() => setLayout("grid")}>▦</button><button className={layout === "list" ? "selected" : ""} onClick={() => setLayout("list")}>☷</button></div></div>
            {view === "drive" && entry.folders.length > 0 && <div className="folder-grid">{entry.folders.map(f => <div key={f.id} className="folder-card-wrap"><button className="folder-card" onClick={() => openFolder(f)}><span className="folder-icon">▰</span><span>{f.name}</span></button><span className="folder-actions">{movingFolderId === f.id ? <select aria-label={`Move folder ${f.name}`} defaultValue="select" onChange={e => { if (e.target.value !== "select") { act(() => request(`/api/v1/folders/${f.id}`, { method: "PATCH", body: JSON.stringify({ parent_id: e.target.value || null }) }), "Folder moved"); setMovingFolderId(null); } }}><option value="select" disabled>Move to…</option><option value="">My drive</option>{allFolders.filter(folder => folder.id !== f.id).map(folder => <option key={folder.id} value={folder.id}>{folder.name}</option>)}</select> : <button title="Move folder" aria-label={`Move ${f.name}`} onClick={() => setMovingFolderId(f.id)}>↗</button>}<button title="Rename folder" aria-label={`Rename ${f.name}`} onClick={() => renameFolder(f)}>✎</button><button title="Move folder to trash" aria-label={`Move ${f.name} to trash`} onClick={() => moveFolderToTrash(f)}><TrashCanIcon /></button></span></div>)}</div>}
            <ItemTable files={shownFiles} folders={[]} destinationFolders={allFolders} layout={layout} onFolder={() => {}} onDownload={download} onTrash={f => act(() => request(`/api/v1/files/${f.id}`, { method: "DELETE" }), "Moved to trash")} onPermanent={() => {}} onRename={renameFile} onMove={(f, target) => act(() => request(`/api/v1/files/${f.id}`, { method: "PATCH", body: JSON.stringify({ folder_id: target }) }), "File moved")} />
          </section></>}
      </div>
    </main>
    {dialog && <div className="dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) setDialog(null); }}><section className="action-dialog" role="dialog" aria-modal="true" aria-labelledby="action-dialog-title"><div className="dialog-mark">{dialog.danger ? "!" : "H"}</div><h2 id="action-dialog-title">{dialog.title}</h2>{dialog.message && <p>{dialog.message}</p>}<form onSubmit={submitDialog}>{dialog.kind === "text" && <label className="dialog-input-label">Name<input autoFocus value={dialog.value} onChange={event => setDialog({ ...dialog, value: event.target.value })} maxLength={255} /></label>}<div className="dialog-actions"><button type="button" className="secondary" onClick={() => setDialog(null)}>Cancel</button><button className={dialog.danger ? "primary dialog-danger" : "primary"} disabled={dialog.kind === "text" && !dialog.value.trim()}>{dialog.submitLabel}</button></div></form></section></div>}
  </div>;
}

function ItemTable({ files, folders, layout, destinationFolders = [], trashMode = false, onFolder, onDownload, onTrash, onPermanent, onRename = () => {}, onMove = () => {} }: { files: Item[]; folders: Item[]; destinationFolders?: Folder[]; layout: string; trashMode?: boolean; onFolder: (f: Item) => void; onDownload: (f: Item) => void; onTrash: (f: Item) => void; onPermanent?: (f: Item) => void; onRename?: (f: Item) => void; onMove?: (f: Item, folderId: string | null) => void }) {
  const [movingId, setMovingId] = useState<string | null>(null);
  if (!files.length && !folders.length) return <div className="empty"><span>▱</span><h3>Nothing here yet</h3><p>Files you add will appear here.</p></div>;
  return <div className={layout === "grid" && !trashMode ? "file-grid" : "file-list"}>{folders.map(f => trashMode ? <article key={f.id} className="file-row"><span className="file-main"><span className="folder-icon">▰</span><span className="file-copy"><b>{f.name}</b><small>Deleted folder</small></span></span><div className="file-actions"><button onClick={() => onFolder(f)}>Restore</button></div></article> : <button key={f.id} onClick={() => onFolder(f)} className="folder-card"><span className="folder-icon">▰</span><span>{f.name}</span></button>)}{files.map(f => <article key={f.id} className={layout === "grid" && !trashMode ? "file-card" : "file-row"}><button className="file-main" onClick={() => trashMode ? onTrash(f) : onDownload(f)}><span className="file-icon">{icon(f.mime_type)}</span><span className="file-copy"><b>{f.name}</b><small>{prettySize(f.size_bytes)}{f.created_at ? ` · ${new Date(f.created_at).toLocaleDateString()}` : ""}</small></span></button><div className="file-actions">{trashMode ? <><button onClick={() => onTrash(f)}>Restore</button><button onClick={() => onPermanent?.(f)}>Delete permanently</button></> : <>{movingId === f.id ? <span className="move-control"><select aria-label={`Move ${f.name}`} defaultValue="select" onChange={e => { if (e.target.value !== "select") { onMove(f, e.target.value || null); setMovingId(null); } }}><option value="select" disabled>Move to…</option><option value="">My drive</option>{destinationFolders.map(folder => <option key={folder.id} value={folder.id}>{folder.name}</option>)}</select><button title="Cancel" onClick={() => setMovingId(null)}>×</button></span> : <><button title="Download" onClick={() => onDownload(f)}>↓</button><button title="Rename" onClick={() => onRename(f)}>Rename</button><button title="Move" onClick={() => setMovingId(f.id)}>Move</button><button className="icon-action" title="Move to trash" aria-label={`Move ${f.name} to trash`} onClick={() => onTrash(f)}><TrashCanIcon /></button></>}</>}</div></article>)}</div>;
}

function PasswordForm({ request, onDone, onError }: { request: (url: string, init?: RequestInit) => Promise<any>; onDone: (message: string) => void; onError: (message: string) => void }) {
  const [current, setCurrent] = useState(""); const [next, setNext] = useState("");
  async function submit(e: FormEvent) { e.preventDefault(); try { await request("/api/v1/auth/change-password", { method: "POST", body: JSON.stringify({ current_password: current, new_password: next }) }); onDone("Password changed. Sign in again with your new password."); setCurrent(""); setNext(""); } catch (e) { onError((e as Error).message); } }
  return <form className="password-form" onSubmit={submit}><label>Change password<input type="password" autoComplete="current-password" placeholder="Current password" minLength={1} value={current} onChange={e => setCurrent(e.target.value)} required /></label><label className="visually-hidden">New password<input type="password" autoComplete="new-password" placeholder="New password (12+ characters)" minLength={12} value={next} onChange={e => setNext(e.target.value)} required /></label><button className="secondary">Update password</button></form>;
}
