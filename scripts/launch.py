"""Start StudyForge and open the reading room in Brave."""
import os
import socket
import subprocess
import threading
from pathlib import Path
from time import sleep

import uvicorn

os.chdir(Path(__file__).resolve().parents[1])
candidates = [
    Path(os.environ.get("PROGRAMFILES", "")) / "BraveSoftware/Brave-Browser/Application/brave.exe",
    Path(os.environ.get("PROGRAMFILES(X86)", "")) / "BraveSoftware/Brave-Browser/Application/brave.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "BraveSoftware/Brave-Browser/Application/brave.exe",
]
brave = next((path for path in candidates if path.is_file()), None)
if brave is None:
    raise SystemExit("Brave was not found. Install Brave to use this launcher.")

with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=port))

    def open_when_ready():
        while not server.started and not server.should_exit:
            sleep(0.1)
        if server.started:
            subprocess.Popen([str(brave), f"http://127.0.0.1:{port}/"])

    threading.Thread(target=open_when_ready, daemon=True).start()
    server.run(sockets=[listener])
