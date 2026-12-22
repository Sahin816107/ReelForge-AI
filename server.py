"""Run the HTTP server and a supervised local worker in one terminal."""

import subprocess, sys, os
from backend.core import ROOT, migrate, env
import uvicorn

if __name__ == "__main__":
    migrate()
    if "--open" in sys.argv:
        import threading, webbrowser

        threading.Timer(
            1.8, webbrowser.open, args=(f"http://127.0.0.1:{env('PORT', '8000')}",)
        ).start()
    worker = subprocess.Popen([sys.executable, "-m", "workers.run"], cwd=ROOT)
    try:
        uvicorn.run("backend.app:app", host="127.0.0.1", port=int(env("PORT", "8000")))
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(worker.pid)])
        else:
            worker.terminate()
        worker.wait()
