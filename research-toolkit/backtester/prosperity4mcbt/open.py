import socket
import webbrowser
from pathlib import Path

from prosperity4mcbt.dashboard_server import ensure_dashboard_server, read_status


VISUALIZER_URL = "http://127.0.0.1:5555/"


def visualizer_running(host: str = "127.0.0.1", port: int = 5555) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def resolve_visualizer_dir(output_file: Path) -> Path | None:
    candidates = []
    resolved_output = output_file.resolve()
    if len(resolved_output.parents) >= 3:
        candidates.append(resolved_output.parents[2] / "visualizer")
    candidates.append(Path.cwd() / "visualizer")
    candidates.append(Path(__file__).resolve().parents[2] / "visualizer")

    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return None


def open_dashboard(output_file: Path) -> None:
    try:
        ensure_dashboard_server(output_file.parent)
    except RuntimeError:
        if read_status(8001) is None:
            print("Dashboard data server did not confirm readiness on http://127.0.0.1:8001/")
            print(f"You can retry manually with: python -m prosperity4mcbt.dashboard_server {output_file.parent}")
            return
    if not visualizer_running():
        visualizer_dir = resolve_visualizer_dir(output_file)
        print("Visualizer frontend is not running on http://127.0.0.1:5555/")
        if visualizer_dir is not None:
            print(f"Start it in another terminal with: cd {visualizer_dir} && npm run dev")
        else:
            print("Start it in another terminal with: cd <repo>/visualizer && npm run dev")
        print("The dashboard data server is already running on http://127.0.0.1:8001/")
        print(f"Then open {VISUALIZER_URL}")
        return

    webbrowser.open(VISUALIZER_URL)
