import html
import ipaddress
import json
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


class MobileViewServer:
    """Opt-in local web server for viewing the latest AI response."""

    def __init__(self, host: str, port: int, token: str):
        self.host = host or "127.0.0.1"
        self.requested_port = int(port or 8765)
        self.token = token or self.generate_token()
        self._server = None
        self._thread = None
        self._lock = threading.Lock()
        self._latest_text = ""
        self._updated_at = 0.0
        self._sequence = 0

    @staticmethod
    def generate_token() -> str:
        return secrets.token_urlsafe(24)

    @property
    def is_running(self) -> bool:
        return self._server is not None

    @property
    def port(self) -> int:
        if self._server:
            return int(self._server.server_address[1])
        return self.requested_port

    @property
    def url(self) -> str:
        return f"http://{self._display_host()}:{self.port}/{self.token}"

    def start(self) -> None:
        if self.is_running:
            return

        handler = self._make_handler()
        last_error = None
        for candidate_port in range(self.requested_port, self.requested_port + 10):
            try:
                self._server = ThreadingHTTPServer((self.host, candidate_port), handler)
                break
            except OSError as exc:
                last_error = exc

        if not self._server:
            raise OSError(f"Unable to start mobile view server: {last_error}")

        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if not self._server:
            return

        server = self._server
        self._server = None
        server.shutdown()
        server.server_close()

    def update_response(self, text: str) -> None:
        with self._lock:
            self._latest_text = text or ""
            self._updated_at = time.time()
            self._sequence += 1

    def latest_payload(self) -> dict:
        with self._lock:
            return {
                "text": self._latest_text,
                "updated_at": self._updated_at,
                "sequence": self._sequence,
            }

    def _make_handler(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "MobileViewServer/1.0"

            def log_message(self, _format, *_args):
                return

            def do_GET(self):
                parsed = urlparse(self.path)
                if parsed.path == "/favicon.ico":
                    self._send_empty(204)
                    return

                if parsed.path == "/api/latest":
                    if not self._authorized(parsed):
                        self._send_text("Forbidden", status=403)
                        return
                    self._send_json(owner.latest_payload())
                    return

                if not self._authorized(parsed):
                    self._send_text("Forbidden", status=403)
                    return

                self._send_html(owner._render_page())

            def _authorized(self, parsed) -> bool:
                token_from_path = parsed.path.strip("/").split("/", 1)[0]
                token_from_query = parse_qs(parsed.query).get("token", [""])[0]
                return owner.token in {token_from_path, token_from_query}

            def _send_empty(self, status: int) -> None:
                self.send_response(status)
                self.end_headers()

            def _send_text(self, text: str, status: int = 200) -> None:
                body = text.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_json(self, data: dict) -> None:
                body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _send_html(self, text: str) -> None:
                body = text.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        return Handler

    def _render_page(self) -> str:
        title = html.escape("AI 学习助手")
        token_json = json.dumps(self.token)
        return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <style>
    :root {{
      color-scheme: light dark;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
    }}
    body {{
      margin: 0;
      background: #f5fafc;
      color: #19313c;
    }}
    main {{
      max-width: 760px;
      margin: 0 auto;
      padding: 16px;
    }}
    header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 12px;
    }}
    h1 {{
      margin: 0;
      font-size: 18px;
      font-weight: 650;
    }}
    #status {{
      color: #5a7480;
      font-size: 13px;
      white-space: nowrap;
    }}
    pre {{
      margin: 0;
      min-height: 60vh;
      white-space: pre-wrap;
      word-break: break-word;
      overflow-wrap: anywhere;
      border: 1px solid #cde5ec;
      border-radius: 10px;
      background: #ffffff;
      padding: 16px;
      font-size: 18px;
      line-height: 1.5;
      box-shadow: 0 8px 28px rgba(42, 93, 110, 0.08);
    }}
    @media (prefers-color-scheme: dark) {{
      body {{
        background: #101820;
        color: #e5f4f7;
      }}
      #status {{
        color: #9cb5bd;
      }}
      pre {{
        background: #16232c;
        color: #eefbff;
        border-color: #28424d;
        box-shadow: none;
      }}
    }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>{title}</h1>
      <span id="status">等待响应</span>
    </header>
    <pre id="response">等待第一次响应...</pre>
  </main>
  <script>
    const token = {token_json};
    const response = document.getElementById("response");
    const statusEl = document.getElementById("status");
    let lastSequence = -1;

    async function refresh() {{
      try {{
        const res = await fetch(`/api/latest?token=${{encodeURIComponent(token)}}`, {{ cache: "no-store" }});
        if (!res.ok) throw new Error(`HTTP ${{res.status}}`);
        const data = await res.json();
        if (data.sequence !== lastSequence) {{
          lastSequence = data.sequence;
          response.textContent = data.text || "等待第一次响应...";
        }}
        statusEl.textContent = data.updated_at
          ? new Date(data.updated_at * 1000).toLocaleTimeString()
          : "等待响应";
      }} catch (err) {{
        statusEl.textContent = "连接中断";
      }}
    }}

    refresh();
    setInterval(refresh, 1500);
  </script>
</body>
</html>"""

    def _display_host(self) -> str:
        if self.host not in {"", "0.0.0.0", "::"}:
            return self.host

        candidates = []
        try:
            candidates.extend(
                item[4][0]
                for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
            )
        except OSError:
            pass

        try:
            candidates.extend(socket.gethostbyname_ex(socket.gethostname())[2])
        except OSError:
            pass

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect(("8.8.8.8", 80))
                address = sock.getsockname()[0]
                candidates.append(address)
        except OSError:
            pass

        unique_candidates = list(dict.fromkeys(candidates))
        preferred = [address for address in unique_candidates if self._is_preferred_lan_ip(address)]
        if preferred:
            return preferred[0]

        usable = [address for address in unique_candidates if self._is_usable_ip(address)]
        if usable:
            return usable[0]

        return "127.0.0.1"

    @staticmethod
    def _is_usable_ip(address: str) -> bool:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False
        return not (ip.is_loopback or ip.is_link_local or ip.is_multicast)

    @staticmethod
    def _is_preferred_lan_ip(address: str) -> bool:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False

        benchmark_net = ipaddress.ip_network("198.18.0.0/15")
        return (
            ip.version == 4 and
            ip.is_private and
            ip not in benchmark_net and
            not (ip.is_loopback or ip.is_link_local or ip.is_multicast)
        )
