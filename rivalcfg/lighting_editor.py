"""
The lighting editor: a web page to choose the colors and the effects of the
mouse, served to the local computer only by the program that animates the LEDs.

::

    rivalcfg-lighting                       # Open the editor
    rivalcfg-lighting --install-autostart   # Run in background at login (Linux)
    rivalcfg-lighting --remove-autostart
"""

import argparse
import json
import os
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import lighting
from .mouse_settings import get_xdg_config_home

HOST = "127.0.0.1"
PORT = 8338

_APP_ID = "rivalcfg-lighting"
_PAGE_PATH = os.path.join(os.path.dirname(__file__), "lighting_editor.html")
_SERVICE_NAME = "rivalcfg-lighting.service"
_SERVICE = """[Unit]
Description=SteelSeries mouse lighting (rivalcfg)

[Service]
ExecStart="%s" -m rivalcfg.lighting_editor --no-browser
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
"""


class _RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if not self._is_allowed():
            self._send_json({"error": "forbidden"}, 403)
        elif self.path == "/":
            with open(_PAGE_PATH, "rb") as file_:
                self._send(file_.read(), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            engine = self.server.engine
            self._send_json(
                {
                    "app": _APP_ID,
                    "status": engine.status,
                    "wireless": engine.wireless,
                    "config": engine.config,
                    "frame": engine.frame,
                }
            )
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        # Requiring JSON prevents other websites from using simple forms
        if (
            not self._is_allowed()
            or self.headers.get("Content-Type") != "application/json"
        ):
            self._send_json({"error": "forbidden"}, 403)
            return
        if self.path != "/api/config":
            self._send_json({"error": "not found"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 4096:
                raise ValueError("invalid length")
            config = lighting.normalize_config(json.loads(self.rfile.read(length)))
        except ValueError as error:
            self._send_json({"error": str(error)}, 400)
            return
        with self.server.config_lock:
            self.server.engine.config = config
            try:
                lighting.save_config(config)
            except OSError as error:
                self._send_json({"error": "not saved: %s" % error}, 500)
                return
        self._send_json({"config": config})

    def _is_allowed(self):
        """Rejects the requests made by other websites."""
        port = self.server.server_address[1]
        hosts = ["%s:%i" % (host, port) for host in (HOST, "localhost")]
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (
            origin is None or origin in ["http://%s" % host for host in hosts]
        )

    def _send_json(self, data, status=200):
        self._send(json.dumps(data).encode(), "application/json", status)

    def _send(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline';"
            " connect-src 'self'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def create_server(engine, port=PORT):
    """Creates the HTTP server of the editor.

    :param rivalcfg.lighting.LightingEngine engine: The engine to control.
    :param int port: The port to listen on.
    :rtype: ThreadingHTTPServer
    """
    server = ThreadingHTTPServer((HOST, port), _RequestHandler)
    server.daemon_threads = True
    server.engine = engine
    server.config_lock = threading.Lock()
    return server


def _is_running(port):
    try:
        with urllib.request.urlopen(
            "http://%s:%i/api/state" % (HOST, port), timeout=2
        ) as response:
            return json.load(response).get("app") == _APP_ID
    except (OSError, ValueError, AttributeError):
        return False


def _get_service_path():
    return os.path.join(get_xdg_config_home(), "systemd", "user", _SERVICE_NAME)


def install_autostart():
    """Installs and starts the systemd user service."""
    path = _get_service_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as file_:
        file_.write(_SERVICE % sys.executable)
    subprocess.check_call(["systemctl", "--user", "daemon-reload"])
    subprocess.check_call(["systemctl", "--user", "enable", _SERVICE_NAME])
    subprocess.check_call(["systemctl", "--user", "restart", _SERVICE_NAME])


def remove_autostart():
    """Stops and removes the systemd user service."""
    if not os.path.isfile(_get_service_path()):
        return
    subprocess.check_call(["systemctl", "--user", "disable", "--now", _SERVICE_NAME])
    os.remove(_get_service_path())
    subprocess.check_call(["systemctl", "--user", "daemon-reload"])


def main(args=None):
    parser = argparse.ArgumentParser(
        prog="rivalcfg-lighting",
        description="Choose the colors and the effects of your mouse",
    )
    parser.add_argument(
        "--no-browser", action="store_true", help="do not open the editor"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--install-autostart",
        action="store_true",
        help="run in background now and at each login (Linux with systemd only)",
    )
    group.add_argument(
        "--remove-autostart", action="store_true", help="undo --install-autostart"
    )
    options = parser.parse_args(args)
    url = "http://%s:%i/" % (HOST, PORT)

    if options.install_autostart or options.remove_autostart:
        try:
            if options.remove_autostart:
                remove_autostart()
                print("Autostart removed.")
            elif not os.path.isfile(_get_service_path()) and _is_running(PORT):
                print("E: rivalcfg-lighting is already running, close it first.")
                return 1
            else:
                install_autostart()
                print("Running in background. Editor: %s" % url)
        except (OSError, subprocess.CalledProcessError) as error:
            print("E: %s" % error)
            return 1
        return 0

    if _is_running(PORT):
        print("Already running. Editor: %s" % url)
        if not options.no_browser:
            webbrowser.open(url)
        return 0

    engine = lighting.LightingEngine(lighting.load_config())
    try:
        server = create_server(engine)
    except OSError as error:
        print("E: Unable to listen on port %i: %s" % (PORT, error))
        return 1

    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("Editor: %s (press Ctrl+C to quit)" % url, flush=True)
    if not options.no_browser:
        webbrowser.open(url)
    try:
        engine.run()
    except KeyboardInterrupt:
        pass
    server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
