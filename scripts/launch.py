"""Open the local reading room once Uvicorn has started."""
import socket
import threading
import webbrowser
from pathlib import Path
import os

import uvicorn

os.chdir(Path(__file__).resolve().parents[1])
with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=port))

    def open_when_ready():
        from time import sleep
        while not server.started and not server.should_exit:
            sleep(0.1)
        if server.started:
            webbrowser.open(f"http://127.0.0.1:{port}/")

    threading.Thread(target=open_when_ready, daemon=True).start()
    server.run(sockets=[listener])
