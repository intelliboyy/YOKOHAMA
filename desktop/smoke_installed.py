"""CI (Windows): install the built setup.exe silently, start the real app, check it, kill it, check nothing is left.

usage: python desktop/smoke_installed.py <path to Visio-IT VMS_x.y.z_x64-setup.exe>
Checks: the installer runs per-user without prompts; the app starts its local service, which comes up on free ports
with the UI and every algorithm's models loaded; ending ONLY the app window process (as Task Manager would) also
ends the service, MediaMTX and ffmpeg (parent watch + job object); the uninstaller runs.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import winreg
from pathlib import Path

import check_bundle
import httpx
import psutil

LOCAL = Path(os.environ["LOCALAPPDATA"])
DATA = LOCAL / "VisioIT Solutions" / "Visio-IT VMS"
OURS = ("visio-backend.exe", "mediamtx.exe", "ffmpeg.exe")


APP: list[subprocess.Popen] = []


def installed_dir() -> Path:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\VisioIT Solutions\Visio-IT VMS") as key:
        path, _ = winreg.QueryValueEx(key, "")
    if not path:
        raise RuntimeError("the installer did not register its per-user install location")
    return Path(path)


def fail(msg: str) -> None:
    print(f"INSTALLED SMOKE FAIL: {msg}", flush=True)
    if APP:
        print("app window process:", "running" if APP[0].poll() is None else f"EXITED with code {APP[0].returncode}", flush=True)
    print("our processes:", ours_running(), flush=True)
    for name in ("backend.log", "mediamtx.log"):
        log = DATA / "logs" / name
        if log.is_file():
            print(f"--- {name} (tail) ---\n" + "\n".join(log.read_text(errors="replace").splitlines()[-60:]), flush=True)
    raise SystemExit(1)


def ours_running() -> list[str]:
    out = []
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() in OURS:
            out.append(f"{p.info['name']}:{p.pid}")
    return out


def main() -> None:
    setup = Path(sys.argv[1])
    print("installing", setup, flush=True)
    r = subprocess.run([str(setup), "/S"], timeout=600)
    if r.returncode != 0:
        fail(f"installer exit code {r.returncode}")
    install = installed_dir()
    exes = [p for p in install.glob("*.exe") if "uninstall" not in p.name.lower()]
    if len(exes) != 1:
        fail(f"expected the app exe in {install}, found {[p.name for p in install.glob('*')]}")
    print("installed:", exes[0], "| bundled service:", (install / "app" / "backend" / "visio-backend.exe").is_file(), flush=True)
    problems = check_bundle.check(install / "app")                # everything arrived with the installer
    if problems:
        fail("installed app is incomplete: " + "; ".join(problems))
    print("installed copy is complete (tools, models, runtime)", flush=True)
    lock = DATA / "runtime.lock"
    lock.unlink(missing_ok=True)

    app = subprocess.Popen([str(exes[0])])
    APP.append(app)
    end = time.time() + 900
    url = None
    while time.time() < end and url is None:
        if app.poll() is not None:
            fail(f"app exited with {app.returncode}")
        try:
            url = json.loads(lock.read_text())["url"]
        except (OSError, ValueError, KeyError):
            time.sleep(3)
    if not url:
        fail("the app's local service never became ready")
    print("service ready at", url, flush=True)
    c = httpx.Client(base_url=url, timeout=30, limits=httpx.Limits(max_keepalive_connections=0))  # no idle-connection races
    st = c.get("/api/v1/auth/status").json()
    if st["setup_required"]:                                      # first start: the administrator account
        r = c.post("/api/v1/auth/setup", json={"username": "smoke", "password": "smoke-test-" + os.urandom(6).hex(),
                                               "name": "Smoke Test", "organization": "CI"})
        if r.status_code != 200:
            fail(f"admin setup {r.status_code}: {r.text[:300]}")
    if httpx.get(f"{url}/api/v1/cameras", timeout=10).status_code != 401:
        fail("the API answered without signing in")
    if "Visio-IT VMS" not in c.get("/").text:
        fail("UI not served")
    rt = None
    while time.time() < end:
        rt = c.get("/api/v1/system/runtime").json()
        if rt["state"] in ("ready", "error"):
            break
        time.sleep(5)
    print("runtime:", rt.get("state"), rt.get("model"), rt.get("device"), rt.get("latency_ms"), "ms", flush=True)
    st = rt.get("self_test") or []
    if rt.get("state") != "ready" or not st or not all(t["ok"] for t in st):
        fail(f"runtime/self-test not ok: {json.dumps(rt)[:1500]}")
    cams = c.get("/api/v1/cameras").json()["items"]
    print("cameras:", [(x["id"], x["name"], x["status"]) for x in cams], flush=True)
    if not any(x["source_type"] == "file" for x in cams):
        fail("demo camera was not added on first run")
    print("running before kill:", ours_running(), flush=True)

    app.kill()                                            # only the window process, like ending it in Task Manager
    app.wait(30)
    deadline = time.time() + 30
    while time.time() < deadline and ours_running():
        time.sleep(1)
    left = ours_running()
    if left:
        fail(f"still running 30 s after the app was killed: {left}")
    print("service, MediaMTX and ffmpeg ended with the app", flush=True)

    uninstaller = next(install.glob("uninstall*.exe"), None)
    if uninstaller:
        result = subprocess.run([str(uninstaller), "/S"], timeout=300)
        if result.returncode != 0:
            fail(f"uninstaller exit code {result.returncode}")
        time.sleep(5)
        print("uninstalled; data kept at", DATA, "exists:", DATA.exists(), flush=True)
    print("INSTALLED SMOKE OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 — report with the app state and service logs
        import traceback
        traceback.print_exc()
        fail(f"{type(exc).__name__}: {exc}")
