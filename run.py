"""
Top-level entry point: starts a lightweight HTTP health server in a background
thread, then runs the main Telegram bot in the foreground asyncio event loop.

The health server is started before the bot so platforms that require an open
port (Replit deployments, Heroku, Docker health checks) see the app as healthy
while Telegram is still connecting.
"""
import os
import runpy
import sys
import threading
import traceback
from http.server import HTTPServer, BaseHTTPRequestHandler


def _port() -> int:
    for name in ("PORT", "REPLIT_PORT", "SERVER_PORT"):
        raw = os.environ.get(name)
        if raw and str(raw).strip().isdigit():
            return int(str(raw).strip())
    return 8080


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status":"ok","bot":"ROSUMI MUSIC BOT"}')

    def log_message(self, *args):
        pass  # suppress access logs


def run_health_server():
    port = _port()
    try:
        server = HTTPServer(("0.0.0.0", port), HealthHandler)
    except OSError as error:
        print(f"[Health] Could not bind port {port}: {error}", flush=True)
        return
    print(f"[Health] HTTP health server running on 0.0.0.0:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass

    # Start health server in a daemon thread (won't block process exit)
    t = threading.Thread(target=run_health_server, daemon=True)
    t.start()

    # Run the bot in the main thread as normal
    try:
        runpy.run_module("SHUKLAMUSIC", run_name="__main__", alter_sys=True)
    except SystemExit:
        raise
    except BaseException:
        traceback.print_exc()
        raise SystemExit(1)
