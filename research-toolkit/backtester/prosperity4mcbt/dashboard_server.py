from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
import contextlib
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.error import URLError
from urllib.request import urlopen


STATE_DIR = Path.home() / ".prosperity4mcbt"
ROOT_FILE = STATE_DIR / "dashboard_root.txt"
PID_FILE = STATE_DIR / "dashboard_server.pid"
DEFAULT_PORT = 8001
STATUS_PATH = "/__prosperity4mcbt__/status.json"
RUN_DASHBOARD_PREFIX = "/__prosperity4mcbt__/runs/"


def _list_runs(current_root: Path) -> tuple[list[dict[str, object]], str | None]:
    current_root = current_root.resolve()
    runs_parent = current_root.parent
    candidates: list[Path] = []

    if runs_parent.exists():
        for child in runs_parent.iterdir():
            if child.is_dir() and (child / "dashboard.json").exists():
                candidates.append(child.resolve())

    if (current_root / "dashboard.json").exists() and current_root.resolve() not in candidates:
        candidates.append(current_root.resolve())

    candidates.sort(
        key=lambda path: (path / "dashboard.json").stat().st_mtime_ns if (path / "dashboard.json").exists() else 0,
        reverse=True,
    )

    runs: list[dict[str, object]] = []
    for run_dir in candidates:
        dashboard_path = run_dir / "dashboard.json"
        stat = dashboard_path.stat()
        runs.append(
            {
                "id": run_dir.name,
                "label": run_dir.name,
                "mtimeMs": int(stat.st_mtime_ns // 1_000_000),
                "dashboardUrl": f"{RUN_DASHBOARD_PREFIX}{run_dir.name}/dashboard.json",
            }
        )

    current_run_id = current_root.name if (current_root / "dashboard.json").exists() else (runs[0]["id"] if runs else None)
    return runs, current_run_id


def clear_state_files() -> None:
    with contextlib.suppress(Exception):
        PID_FILE.unlink()
    with contextlib.suppress(Exception):
        ROOT_FILE.unlink()


def process_command(pid: int) -> str | None:
    try:
        completed = subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        return None

    command = completed.stdout.strip()
    return command or None


def is_dashboard_server_process(pid: int) -> bool:
    command = process_command(pid)
    return command is not None and "prosperity4mcbt.dashboard_server" in command


class DashboardRequestHandler(SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == STATUS_PATH:
            self._serve_status()
            return
        if path.startswith(RUN_DASHBOARD_PREFIX):
            self._serve_run_dashboard(path)
            return
        super().do_GET()

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def log_message(self, format: str, *args) -> None:
        return

    def _serve_status(self) -> None:
        root = Path(getattr(self, "directory", ".")).resolve()
        dashboard_path = root / "dashboard.json"
        dashboard_exists = dashboard_path.exists()
        runs, current_run_id = _list_runs(root)
        payload = {
            "root": str(root),
            "dashboardExists": dashboard_exists,
            "dashboardMtimeMs": int(dashboard_path.stat().st_mtime_ns // 1_000_000) if dashboard_exists else None,
            "dashboardSizeBytes": int(dashboard_path.stat().st_size) if dashboard_exists else None,
            "currentRunId": current_run_id,
            "runs": runs,
        }
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_run_dashboard(self, path: str) -> None:
        root = Path(getattr(self, "directory", ".")).resolve()
        runs, _ = _list_runs(root)
        parts = [unquote(part) for part in path.split("/") if part]
        if len(parts) != 4 or parts[:2] != ["__prosperity4mcbt__", "runs"] or parts[3] != "dashboard.json":
            self.send_error(404)
            return

        run_id = parts[2]
        matching = next((run for run in runs if run["id"] == run_id), None)
        if matching is None:
            self.send_error(404)
            return

        dashboard_path = root.parent / run_id / "dashboard.json"
        if not dashboard_path.exists():
            self.send_error(404)
            return

        body = dashboard_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve_dashboard(root: Path, port: int = 8001) -> None:
    root = root.resolve()
    handler = partial(DashboardRequestHandler, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def read_pid() -> int | None:
    try:
        return int(PID_FILE.read_text().strip())
    except Exception:
        return None


def read_root() -> Path | None:
    try:
        return Path(ROOT_FILE.read_text().strip()).resolve()
    except Exception:
        return None


def terminate_existing_server() -> None:
    pid = read_pid()
    if pid is None:
        clear_state_files()
        return
    if not is_alive(pid):
        clear_state_files()
        return
    if not is_dashboard_server_process(pid):
        clear_state_files()
        return

    with contextlib.suppress(Exception):
        os.kill(pid, signal.SIGTERM)
    deadline = time.time() + 2.0
    while time.time() < deadline and is_alive(pid):
        time.sleep(0.05)
    if is_alive(pid):
        with contextlib.suppress(Exception):
            os.kill(pid, signal.SIGKILL)

    clear_state_files()


def wait_for_server(port: int, timeout_seconds: float = 5.0) -> None:
    deadline = time.time() + timeout_seconds
    url = f"http://127.0.0.1:{port}{STATUS_PATH}"
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=0.5) as response:
                if response.status == 200:
                    return
        except URLError:
            time.sleep(0.05)
        except Exception:
            time.sleep(0.05)
    raise RuntimeError(f"dashboard server did not become ready on port {port}")


def read_status(port: int, timeout_seconds: float = 1.0) -> dict[str, object] | None:
    url = f"http://127.0.0.1:{port}{STATUS_PATH}"
    try:
        with urlopen(url, timeout=timeout_seconds) as response:
            if response.status != 200:
                return None
            return json.loads(response.read().decode("utf-8"))
    except Exception:
        return None


def ensure_dashboard_server(root: Path, port: int = DEFAULT_PORT) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    root = root.resolve()
    status = read_status(port)
    if status is not None:
        try:
            served_root = Path(str(status["root"])).resolve()
        except Exception:
            served_root = None

        if served_root == root:
            ROOT_FILE.write_text(str(root))
            return
        if served_root is not None and served_root.parent == root.parent:
            return

    current_pid = read_pid()
    if current_pid is not None:
        if not is_alive(current_pid) or not is_dashboard_server_process(current_pid):
            clear_state_files()
        else:
            terminate_existing_server()

    ROOT_FILE.write_text(str(root))

    process = subprocess.Popen(
        [sys.executable, "-m", "prosperity4mcbt.dashboard_server", str(root), str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    PID_FILE.write_text(str(process.pid))
    try:
        wait_for_server(port)
        return
    except RuntimeError:
        # The server can occasionally win the bind race but lose the first few readiness
        # probes; keep polling briefly before surfacing an error to the caller.
        grace_deadline = time.time() + 5.0
        while time.time() < grace_deadline:
            if read_status(port) is not None:
                return
            if process.poll() is not None:
                break
            time.sleep(0.1)
        raise


def main() -> None:
    if len(sys.argv) not in (2, 3):
        raise SystemExit("usage: python -m prosperity4mcbt.dashboard_server <root> [port]")

    root = Path(sys.argv[1]).resolve()
    port = int(sys.argv[2]) if len(sys.argv) == 3 else 8001

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    previous_root = read_root()
    current_pid = read_pid()
    status = read_status(port)

    if current_pid is not None and (not is_alive(current_pid) or not is_dashboard_server_process(current_pid)):
        clear_state_files()
        current_pid = None
        previous_root = None

    if current_pid is not None and is_alive(current_pid) and previous_root == root and status is not None:
        print(f"Dashboard server already running on http://127.0.0.1:{port}/ for {root}")
        return

    if current_pid is not None and is_alive(current_pid) and previous_root != root:
        terminate_existing_server()

    ROOT_FILE.write_text(str(root))
    PID_FILE.write_text(str(os.getpid()))

    try:
        serve_dashboard(root, port)
    finally:
        with contextlib.suppress(Exception):
            if read_pid() == os.getpid():
                PID_FILE.unlink()


if __name__ == "__main__":
    main()
