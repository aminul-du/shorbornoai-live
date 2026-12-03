import base64
import hashlib
import hmac
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ALLOWED_ORIGINS = {
    "https://shorbornoai.live",
    "https://voice.shorbornoai.live",
    "http://127.0.0.1:19080",
    "http://127.0.0.1:19081",
}


def load_env_defaults():
    cfg = {
        "LIVEKIT_URL": os.environ.get("LIVEKIT_URL", "wss://livekit.mcoreai.dev"),
        "LIVEKIT_API_KEY": os.environ.get("LIVEKIT_API_KEY", ""),
        "LIVEKIT_API_SECRET": os.environ.get("LIVEKIT_API_SECRET", ""),
    }
    for env_path in ("/srv/shorborno-agent/.env", "/opt/workspace/shorbornoai-live/.env"):
        if os.path.isfile(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for raw in f:
                        line = raw.strip()
                        if not line or line.startswith("#") or "=" not in line:
                            continue
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip('"').strip("'")
                        if k in cfg and not cfg[k]:
                            cfg[k] = v
            except OSError:
                pass
    return cfg


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def mint_livekit_jwt(api_key: str, api_secret: str, room: str, identity: str) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "exp": now + 3600,
        "iss": api_key,
        "nbf": now - 5,
        "sub": identity,
        "name": identity,
        "video": {
            "room": room,
            "roomJoin": True,
            "canPublish": True,
            "canSubscribe": True,
            "canPublishData": True,
        },
    }
    signing_input = f"{b64url(json.dumps(header, separators=(',', ':')).encode())}.{b64url(json.dumps(payload, separators=(',', ':')).encode())}"
    sig = hmac.new(api_secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{b64url(sig)}"


class LiveApiHandler(BaseHTTPRequestHandler):
    def _set_cors(self):
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
        else:
            self.send_header("Access-Control-Allow-Origin", "https://voice.shorbornoai.live")
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self._set_cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._set_cors()
        self.end_headers()

    def do_GET(self):
        cfg = load_env_defaults()
        if self.path in ("/", "/health", "/v1/status"):
            self._send_json(
                200,
                {
                    "status": "ok",
                    "service": "api.shorbornoai.live",
                    "bind": "127.0.0.1:19082",
                    "policy": "#MCORE-NET-001",
                    "livekit_configured": bool(cfg["LIVEKIT_API_KEY"] and cfg["LIVEKIT_API_SECRET"]),
                    "ws_url": cfg["LIVEKIT_URL"],
                },
            )
            return
        self._send_json(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/v1/token":
            self._send_json(404, {"error": "not_found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            req = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json(400, {"error": "invalid_json"})
            return

        room = str(req.get("room", "shorborno-showcase")).strip()[:64] or "shorborno-showcase"
        identity = str(req.get("identity", f"guest-{int(time.time())}")).strip()[:64] or "guest"

        cfg = load_env_defaults()
        if not (cfg["LIVEKIT_API_KEY"] and cfg["LIVEKIT_API_SECRET"]):
            self._send_json(
                503,
                {
                    "error": "LiveKit API credentials not yet populated in /opt/workspace/shorbornoai-live/.env or /srv/shorborno-agent/.env",
                    "ws_url": cfg["LIVEKIT_URL"],
                },
            )
            return

        token = mint_livekit_jwt(cfg["LIVEKIT_API_KEY"], cfg["LIVEKIT_API_SECRET"], room, identity)
        self._send_json(
            200,
            {
                "token": token,
                "ws_url": cfg["LIVEKIT_URL"],
                "room": room,
                "identity": identity,
            },
        )

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 19082), LiveApiHandler).serve_forever()
