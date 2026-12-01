"""Start one stable StudyForge server and open it in Brave."""
import json
import os
import socket
import subprocess
import threading
from pathlib import Path
from time import sleep
from urllib.error import URLError
from urllib.request import urlopen

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
HOST, PORT = "127.0.0.1", 8765
URL = f"http://{HOST}:{PORT}/"

def find_brave() -> Path:
    candidates = [
        Path(os.environ.get("PROGRAMFILES", "")) / "BraveSoftware/Brave-Browser/Application/brave.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "BraveSoftware/Brave-Browser/Application/brave.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "BraveSoftware/Brave-Browser/Application/brave.exe",
    ]
    brave = next((path for path in candidates if path.is_file()), None)
    if brave is None:
        raise SystemExit("Brave was not found. Install Brave to use this launcher.")
    return brave

def existing_studyforge() -> bool:
    try:
        with urlopen(f"http://{HOST}:{PORT}/health", timeout=2) as response:
            body = json.load(response)
            return response.status == 200 and body.get("status") == "ok" and "service" in body
    except (OSError, URLError, ValueError):
        return False

def main() -> None:
    brave = find_brave()
    if existing_studyforge():
        subprocess.Popen([str(brave), URL])
        print(f"StudyForge is already running at {URL}")
        return
    with socket.socket() as listener:
        try:
            listener.bind((HOST, PORT))
        except OSError as exc:
            raise SystemExit(f"Port {PORT} is in use by another app. Close it and start StudyForge again.") from exc
        server = uvicorn.Server(uvicorn.Config("app.main:app", host=HOST, port=PORT))
        def open_when_ready() -> None:
            while not server.started and not server.should_exit:
                sleep(0.1)
            if server.started:
                subprocess.Popen([str(brave), URL])
        threading.Thread(target=open_when_ready, daemon=True).start()
        server.run(sockets=[listener])

if __name__ == "__main__":
    main()
