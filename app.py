#!/usr/bin/env python3
"""SignCounter: ASL-first parcel counter for Deaf customers.
Real mode: Sign-Speak API (iris.5.glance) via SIGN_SPEAK_API_KEY env.
Mock mode (no key): deterministic canned translation, clearly labelled MOCK.
Stdlib only."""
import json, os, re, time, uuid, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

API = "https://api.sign-speak.com/v1"
KEY = os.environ.get("SIGN_SPEAK_API_KEY", "")

INTENTS = [
    ("pickup", ["pick up", "pickup", "collect", "my package", "parcel", "delivery arrived"]),
    ("return", ["return", "send back", "refund", "wrong item", "damaged"]),
    ("address_change", ["address", "wrong address", "change address", "moved"]),
    ("lost", ["lost", "missing", "never arrived", "where is"]),
    ("hours", ["open", "close", "hours", "when"]),
    ("help", ["help", "problem", "complaint", "manager"]),
]
ACTIONS = {
    "pickup": ("Show pickup code screen; staff fetch parcel, no voice call needed.", "P2"),
    "return": ("Print return label; show drop-box location on screen.", "P2"),
    "address_change": ("Open address-edit form (large text); confirm by tapping, not speaking.", "P1"),
    "lost": ("Open lost-parcel case; give visual case number + text updates.", "P1"),
    "hours": ("Display opening hours in large text + signing avatar reply.", "P3"),
    "help": ("Alert staff with visual flag; offer text chat.", "P1"),
    "general": ("Show transcript to staff; offer text chat + avatar reply.", "P3"),
}

def classify(text: str) -> str:
    t = text.lower()
    best, score = "general", 0
    for name, keys in INTENTS:
        s = sum(1 for k in keys if k in t)
        if s > score:
            best, score = name, s
    return best

def make_ticket(text: str, segments=None, source="mock") -> dict:
    intent = classify(text)
    action, prio = ACTIONS[intent]
    return {"ticket_id": "SC-" + uuid.uuid4().hex[:6].upper(), "intent": intent,
            "priority": prio, "transcript": text, "segments": segments or [],
            "staff_action": action, "source": source,
            "reply_text": f"Got it. {action} Your ticket is shown on screen.",
            "created_at": int(time.time())}

def to_srt(segments) -> str:
    def ts(s):
        ms = int(round(s * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); sec, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"
    return "\n\n".join(f"{i+1}\n{ts(a.get('start',0))} --> {ts(a.get('end',0))}\n{a.get('text','')}"
                       for i, a in enumerate(segments)) + ("\n" if segments else "")

class SignSpeak:
    """Real client per docs.sign-speak.com/quickstart."""
    def __init__(self, key=KEY, opener=None):
        self.key, self.opener = key, opener or urllib.request.urlopen
    def _req(self, method, path, body=None, headers=None):
        h = {"Authorization": f"Bearer {self.key}", **(headers or {})}
        data = json.dumps(body).encode() if body is not None else None
        if data: h["Content-Type"] = "application/json"
        req = urllib.request.Request(API + path, data=data, headers=h, method=method)
        with self.opener(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    def translate_url(self, url, model="iris.5.glance"):
        _, job = self._req("POST", "/sign/translations",
            {"model": model, "input": {"url": url}, "sign_language": "ase",
             "language": "en", "response_format": "srt"},
            {"Idempotency-Key": str(uuid.uuid4())})
        return job
    def poll(self, job_id, tries=60, sleep=2):
        for _ in range(tries):
            _, job = self._req("GET", f"/sign/translations/{job_id}")
            if job.get("status") in ("completed", "failed", "rejected"):
                return job
            time.sleep(sleep)
        raise TimeoutError(job_id)
    def signing_avatar(self, text):
        return self._req("POST", "/sign/generations", {"input": {"text": text}})[1]

MOCK = {"text": "Hello, I want to pick up my package. It arrived yesterday.",
        "segments": [{"start": 0.0, "end": 2.4, "text": "Hello, I want to pick up my package."},
                     {"start": 2.4, "end": 4.1, "text": "It arrived yesterday."}]}

def handle_translate(payload: dict) -> dict:
    url = (payload.get("video_url") or "").strip()
    if KEY and url:
        client = SignSpeak()
        job = client.translate_url(url)
        done = client.poll(job["id"]) if job.get("id") else job
        if done.get("status") != "completed":
            return {"error": f"translation {done.get('status')}", "job": done}
        t = make_ticket(done.get("text", ""), done.get("segments"), source="sign-speak:iris.5.glance")
    elif payload.get("text"):  # staff typed / pasted transcript path
        t = make_ticket(payload["text"], source="typed")
    else:
        t = make_ticket(MOCK["text"], MOCK["segments"], source="MOCK-no-api-key")
    t["srt"] = to_srt(t["segments"])
    t["mode"] = "real" if KEY else "mock"
    return t

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, (Path(__file__).parent / "static/index.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/health":
            self._send(200, {"ok": True, "mode": "real" if KEY else "mock", "model": "iris.5.glance"})
        else: self._send(404, {"error": "not found"})
    def do_POST(self):
        if self.path != "/api/translate": return self._send(404, {"error": "not found"})
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            self._send(200, handle_translate(payload))
        except Exception as e:
            self._send(502, {"error": str(e)})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print(f"SignCounter http://127.0.0.1:{port} mode={'real' if KEY else 'mock'}")
    HTTPServer(("127.0.0.1", port), H).serve_forever()
