"""Read recent unread Gmail messages with read-only desktop OAuth."""

import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
from html.parser import HTMLParser
import json
from pathlib import Path
import secrets
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse, parse_qs
from urllib.request import Request, urlopen
import webbrowser


ROOT = Path(__file__).resolve().parents[3]
CLIENT_SECRET = ROOT / "credentials" / "gmail_oauth_client.json"
TOKEN_FILE = ROOT / ".local" / "gmail_token.json"
SCOPES = "https://www.googleapis.com/auth/gmail.readonly"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API_ROOT = "https://gmail.googleapis.com/gmail/v1/users/me"


class _TextFromHtml(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def _decode_body(payload):
    candidates = []

    def walk(part):
        data = part.get("body", {}).get("data")
        if data:
            decoded = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")
            candidates.append((part.get("mimeType", ""), decoded))
        for child in part.get("parts", []):
            walk(child)

    walk(payload)
    plain = next((body for mime, body in candidates if mime == "text/plain"), None)
    if plain is not None:
        return plain
    html = next((body for mime, body in candidates if mime == "text/html"), "")
    parser = _TextFromHtml()
    parser.feed(html)
    return " ".join(" ".join(parser.parts).split())


def _post_form(url, fields):
    data = urlencode(fields).encode("utf-8")
    request = Request(url, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def _authorize(client_id, client_secret):
    callback = {"code": None, "state": None, "error": None}
    state = secrets.token_urlsafe(24)

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            params = parse_qs(urlparse(self.path).query)
            callback["code"] = params.get("code", [None])[0]
            callback["state"] = params.get("state", [None])[0]
            callback["error"] = params.get("error", [None])[0]
            body = b"Kit Gmail authorization complete. You can close this tab."
            self.send_response(200 if callback["code"] else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format, *_args):
            pass

    server = HTTPServer(("127.0.0.1", 0), CallbackHandler)
    server.timeout = 180
    redirect_uri = f"http://127.0.0.1:{server.server_port}/"
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    url = f"{AUTH_URL}?{urlencode(params)}"
    print("[GMAIL] Opening browser for read-only Gmail authorization...")
    webbrowser.open(url)
    try:
        server.handle_request()
    finally:
        server.server_close()
    if callback["state"] != state or not callback["code"]:
        raise RuntimeError(f"Gmail authorization failed: {callback['error'] or 'no authorization response received'}")
    token = _post_form(TOKEN_URL, {
        "code": callback["code"],
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    })
    token["expires_at"] = time.time() + token.get("expires_in", 3600)
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps(token), encoding="utf-8")
    TOKEN_FILE.chmod(0o600)
    return token


def _credentials():
    if not CLIENT_SECRET.is_file():
        raise FileNotFoundError(
            f"Gmail is not configured. Add a Google Desktop OAuth client JSON at {CLIENT_SECRET}."
        )
    config = json.loads(CLIENT_SECRET.read_text(encoding="utf-8"))
    app = config.get("installed") or config.get("web") or {}
    client_id, client_secret = app.get("client_id"), app.get("client_secret")
    if not client_id or not client_secret:
        raise ValueError("The Gmail OAuth JSON must contain installed or web client credentials.")
    token = json.loads(TOKEN_FILE.read_text(encoding="utf-8")) if TOKEN_FILE.is_file() else None
    if token and token.get("expires_at", 0) <= time.time() and token.get("refresh_token"):
        token = _post_form(TOKEN_URL, {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": token["refresh_token"],
            "grant_type": "refresh_token",
        }) | {"refresh_token": token["refresh_token"]}
        token["expires_at"] = time.time() + token.get("expires_in", 3600)
        TOKEN_FILE.write_text(json.dumps(token), encoding="utf-8")
        TOKEN_FILE.chmod(0o600)
    elif token and token.get("expires_at", 0) <= time.time():
        token = None
    if not token or not token.get("access_token"):
        token = _authorize(client_id, client_secret)
    return token["access_token"]


def _gmail_get(path, access_token, params=None):
    url = f"{API_ROOT}/{path}"
    if params:
        url += "?" + urlencode(params)
    request = Request(url, headers={"Authorization": f"Bearer {access_token}"})
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gmail API returned HTTP {error.code}: {detail[:500]}") from error


def get_unread_emails():
    """Return unread message content without changing Gmail."""
    token = _credentials()
    listed = _gmail_get("messages", token, {"q": "is:unread", "maxResults": 500})
    emails = []
    while True:
        for item in listed.get("messages", []):
            message = _gmail_get(f"messages/{item['id']}", token, {"format": "full"})
            headers = {
                header["name"].casefold(): header["value"]
                for header in message.get("payload", {}).get("headers", [])
            }
            emails.append({
                "from": headers.get("from", "Unknown sender")[:300],
                "subject": headers.get("subject", "(no subject)")[:500],
                "date": headers.get("date", ""),
                "snippet": message.get("snippet", "")[:500],
                "body": _decode_body(message.get("payload", {}))[:3000],
            })
        page_token = listed.get("nextPageToken")
        if not page_token:
            break
        listed = _gmail_get("messages", token, {"q": "is:unread", "maxResults": 500, "pageToken": page_token})
    return {"count": len(emails), "messages": emails}


def count_unread_emails():
    """Count unread Gmail messages without fetching their content."""
    token = _credentials()
    total = 0
    page_token = None
    while True:
        params = {"q": "is:unread", "maxResults": 500}
        if page_token:
            params["pageToken"] = page_token
        listed = _gmail_get("messages", token, params)
        total += len(listed.get("messages", []))
        page_token = listed.get("nextPageToken")
        if not page_token:
            return {"unread_count": total}
