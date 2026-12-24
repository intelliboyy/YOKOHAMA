## Fix: WebView2 page-load failures on startup and navigation (desktop launcher)

### Problem
The Windows desktop app (Tauri/WebView2) can show a page-load error on launch or after navigating. Reading `backend/app/desktop.py` found these causes.

### Changes
**`backend/app/desktop.py`**
- [x] `announce()` no longer prints `VISIO_READY` when the readiness loop times out; it prints `VISIO_FAILED <reason> | logs: <path>` and shuts the server down.
- [x] Readiness also checks that `GET /` returns HTML (UI is mounted), not just `/api/v1/auth/status`.
- [x] Real single-instance lock (`msvcrt.locking` / `fcntl.flock`) taken before starting; a second launch waits for the first instance instead of starting a duplicate stack.
- [x] Parent-window exit is graceful: `exit_with_parent` sets `server.should_exit` (no `os._exit`). `runtime.lock` records the backend PID and `process_created_at` so a recycled PID is not treated as a live instance. The Tauri shell sends `SHUTDOWN` on stdin and waits before killing the child.
- [x] `Supervised._run` handles `OSError` from `Popen` (missing/blocked `mediamtx.exe`) with logging and back-off.
- [x] First-run marker is written only when the demo-camera seed request succeeded (failed POST leaves `.first-run-done` unset so the next launch retries). Webcam add is best-effort.
- [x] `encoding="utf-8"` on all `read_text` / `write_text`.
- [x] Resolved `VMS_UI_DIR` is logged; startup fails loudly if `ui/index.html` is missing.

**Static UI mount (`backend/app/main.py`)**
- [x] `Cache-Control: no-cache` for HTML and `.txt` RSC payloads; `immutable` for `/_next/static/*` (stale `index.html` pointing at deleted chunks after an update). 404s for those UI paths use `no-store`.
- [ ] 404 fallback only for extension-less paths outside `/api`, `/ws`, `/_next`. (Not changed here; FastAPI `StaticFiles(..., html=True)` still serves the export.)

**Desktop shell (`desktop/src-tauri`, splash, installer smoke)**
- [x] Tauri reads `VISIO_FAILED` and shows it in the splash instead of navigating to a dead URL.
- [x] Splash error text is assigned with `textContent` (no HTML injection); the Rust side JSON-encodes the message before `window.eval`.
- [x] Installed-app smoke test locates the install from the per-user registry key (not a hardcoded `%LOCALAPPDATA%\Visio-IT VMS` path) and fails if uninstall exits non-zero.

**To verify (not changed here)**
- `mediamtx_alive()` against MediaMTX external auth (watchdog may kill a healthy MediaMTX).
- CSRF origin check vs. dynamic API port and WebView origin.

### Test plan
- [ ] Launch with `ui/` removed: expect `VISIO_FAILED`, not a blank window.
- [ ] Double-click the app twice quickly: one backend, one MediaMTX.
- [ ] Close first window while a second is open: backend stays up.
- [ ] Rebuild the UI, relaunch with an old WebView2 cache: no `ChunkLoadError`.
- [ ] Block 8765 beforehand: login and setup POSTs still work.
