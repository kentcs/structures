"""Run the workspace browser smoke test without writing to a real profile."""
import http.server
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading

here = Path(__file__).resolve().parent
play = here.parent
ready = threading.Event()
result = {}

class Server(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(play), **kwargs)

    def do_GET(self):
        if self.path == "/__test":
            body = (here / "browser-check.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_POST(self):
        if self.path != "/__test_result":
            self.send_error(404)
            return
        result.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(204)
        self.end_headers()
        ready.set()

    def log_message(self, *_):
        pass

with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    chrome = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    for size in ("1280,850", "440,900"):
        with tempfile.TemporaryDirectory(prefix="trinket-browser-") as profile:
            ready.clear()
            result.clear()
            proc = subprocess.Popen([chrome, "--headless", "--no-first-run",
                "--disable-gpu", "--disable-background-networking",
                "--user-data-dir=" + profile, "--window-size=" + size,
                f"http://127.0.0.1:{server.server_port}/__test"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                if not ready.wait(65):
                    raise SystemExit("The browser did not report a result")
            finally:
                proc.terminate()
                try:
                    proc.wait(6)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            print(size + ":", flush=True)
            for check in result.get("results", []):
                print("  PASS", check, flush=True)
            if result.get("error"):
                raise SystemExit(result["error"])
