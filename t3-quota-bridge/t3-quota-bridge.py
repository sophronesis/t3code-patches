#!/usr/bin/env python3
"""t3-quota-bridge: z.ai + OpenRouter quotas for T3 Code's Usage limits.

T3 Code can pool subscription quotas from an "HTTP quota source" (docs/user/usage.md):
a GET endpoint returning {"version":1,"accounts":[{id,label,windows:[...]}]} where
each window is {id, kind: session|weekly|monthly|other, label, usedPercent, resetsAt}.

This server polls the upstreams T3 Code cannot read itself and serves the pooled
result on 127.0.0.1:8747 (any path):

  - z.ai:   api.z.ai/api/monitor/usage/quota/limit with the raw API key (NO
    Bearer prefix) stored in opencode's sqlite (integration zai-coding-plan);
    unit 3/number 5 = 5h rolling window, unit 6 = weekly
  - OpenRouter: openrouter.ai/api/v1/auth/key (+/credits) with the key from
    opencode's sqlite (integration openrouter), falling back to
    ~/.claude-code-router/config.json -> percent of the key's $ limit used

Claude is NOT served here: T3 Code's own claude provider probe reports the same
5h/weekly windows, and the patched t3code (packages/t3code-unfolded,
usage-bars.patch) shows every provider at once, so a bridge copy was a duplicate.

Account fields read by the patched t3code: accentColor (#rrggbb bar color),
iconDriver (provider logo, e.g. openrouter), per-window windowDurationMins
(pace tick) and driver: the patched server turns an account with a driver into
a hub account of that driver, which the stock mobile app (UI fixed in the APK)
draws as bars under that provider instead of a text card. Upstream t3code
ignores them. providerInstanceId is kept for
upstream builds, whose thread details card only shows accounts bound to the
thread's provider instance.

Each source refreshes in a background thread every 30s and requests answer
from memory, so a slow upstream never makes t3 (10s timeout, 60s poll) give up.
A failed upstream fetch keeps the last good account data (no clobbering with
errors - lesson from the opencode zai-quota plugin); a source with no data yet
is simply omitted from the response.
"""

import json
import os
import sqlite3
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("T3_QUOTA_BRIDGE_PORT", "8747"))
REFRESH_EVERY = 30  # t3 polls every 60s, so each poll sees data <= 30s old
FIRST_WAIT = 5  # max seconds a request waits for sources' first reads
OPENCODE_DB = os.path.expanduser("~/.local/share/opencode/opencode.db")
CCR_CONFIG = os.path.expanduser("~/.claude-code-router/config.json")
ZAI_QUOTA_URL = "https://api.z.ai/api/monitor/usage/quota/limit"
OPENROUTER_KEY_URL = "https://openrouter.ai/api/v1/auth/key"

# upstream t3code binds thread details rows to these provider instances
INSTANCE_OPENCODE = "opencode"
INSTANCE_CLAUDE_CODE = "claude-code"

# bar colors (#rrggbb, drawn at ~35% opacity like t3's own bars)
ZAI_COLOR = "#4c8df6"
OPENROUTER_COLOR = "#9b7bea"


def log(msg):
    print(f"[t3-quota-bridge] {msg}", file=sys.stderr, flush=True)


def iso_ms(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def fetch_json(url, headers, timeout=10):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


# ---------------------------------------------------------------- z.ai

def zai_key():
    """Raw z.ai API key from opencode's credential store (read-only)."""
    db = sqlite3.connect(f"file:{OPENCODE_DB}?mode=ro", uri=True, timeout=2)
    try:
        rows = db.execute(
            "select id, value, active from credential "
            "where integration_id = 'zai-coding-plan'"
        ).fetchall()
    finally:
        db.close()
    # active credential first, then the rest
    rows.sort(key=lambda r: -r[2])
    for _cid, value, _active in rows:
        key = (json.loads(value) or {}).get("key")
        if key:
            return key
    raise ValueError("no zai-coding-plan credential with a key in opencode.db")


def zai_account():
    key = zai_key()
    data = fetch_json(ZAI_QUOTA_URL, {"Authorization": key})  # raw key, NO Bearer
    if not isinstance(data, dict) or data.get("code") != 200:
        raise ValueError(f"z.ai quota error: {json.dumps(data)[:200]}")
    limits = (data.get("data") or {}).get("limits") or []
    windows = []
    for lim in limits:
        unit, number = lim.get("unit"), lim.get("number")
        if unit == 3:
            wid, kind, label, mins = "5h", "session", "Session", number * 60
        elif unit == 6:
            wid, kind, label, mins = "weekly", "weekly", "Weekly", 7 * 24 * 60
        else:
            # unknown unit encoding: no duration guess, no pace tick
            wid, kind, label = f"unit{unit}", "other", f"{number}d" if number else str(unit)
            mins = None
        win = {
            "id": wid,
            "kind": kind,
            "label": label,
            "usedPercent": int(lim.get("percentage", 0)),
            **({"windowDurationMins": mins} if mins else {}),
        }
        if lim.get("nextResetTime"):
            win["resetsAt"] = iso_ms(lim["nextResetTime"])
        windows.append(win)
    if not windows:
        raise ValueError("z.ai quota response had no limits")
    level = (data.get("data") or {}).get("level")
    return {
        "id": "zai",
        "label": "z.ai Coding Plan" + (f" ({level})" if level else ""),
        "providerInstanceId": INSTANCE_OPENCODE,
        "accentColor": ZAI_COLOR,
        # mobile pool: OpenCode (logo + blue), the client z.ai is used through
        "driver": "opencode",
        "windows": windows,
    }


# ---------------------------------------------------------------- OpenRouter

def openrouter_key():
    """Key from opencode's credential store, falling back to the ccr config."""
    db = sqlite3.connect(f"file:{OPENCODE_DB}?mode=ro", uri=True, timeout=2)
    try:
        rows = db.execute(
            "select value from credential "
            "where integration_id = 'openrouter' order by active desc, time_updated desc"
        ).fetchall()
    finally:
        db.close()
    for (value,) in rows:
        key = (json.loads(value) or {}).get("key")
        if key:
            return key
    try:
        with open(CCR_CONFIG) as f:
            cfg = json.load(f)
        provider = next(p for p in cfg.get("Providers", []) if p.get("name") == "openrouter")
        key = provider.get("api_key")
        if key:
            return key
    except (OSError, ValueError, StopIteration) as e:
        log(f"ccr config fallback failed: {e}")
    raise ValueError("no openrouter key in opencode.db or ~/.claude-code-router/config.json")


def openrouter_account():
    key = openrouter_key()
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}
    data = fetch_json(OPENROUTER_KEY_URL, headers).get("data") or {}
    limit, usage = data.get("limit"), data.get("usage", 0)
    # a key $ cap is the only thing that maps to a 0..100 window; account
    # credits (total_credits - total_usage) have no reset, so they stay on
    # the zai-quota pill / openrouter_usage tool instead
    if not isinstance(limit, (int, float)) or limit <= 0:
        raise ValueError("openrouter key has no $ limit, nothing to show as a window")
    windows = [
        {
            "id": "key",
            "kind": "other",
            "label": "Key limit",
            "usedPercent": max(0, min(100, round(100.0 * usage / limit))),
        }
    ]
    return {
        "id": "openrouter",
        "label": "OpenRouter",
        "providerInstanceId": INSTANCE_CLAUDE_CODE,
        "accentColor": OPENROUTER_COLOR,
        "iconDriver": "openrouter",
        # mobile pool of its own; the mobile app has an openrouter logo
        "driver": "openrouter",
        "windows": windows,
    }


# ---------------------------------------------------------------- server

class Bridged:
    """One upstream source, refreshed every REFRESH_EVERY seconds by its own
    thread. get() never waits on the network (only up to FIRST_WAIT for the
    very first read), so a slow or hung upstream can't push a request past t3's
    10s timeout - that dropped every poll (BrokenPipe) during a DNS outage on
    2026-11-30. A failed fetch keeps the last good data."""

    def __init__(self, name, fn):
        self.name = name
        self.fn = fn
        self.good = None
        self.ready = threading.Event()
        threading.Thread(target=self._loop, name=name, daemon=True).start()

    def _loop(self):
        while True:
            try:
                self.good = self.fn()
            except Exception as e:
                if self.good is None:
                    log(f"{self.name}: fetch failed, no data yet: {e}")
                else:
                    log(f"{self.name}: fetch failed ({e}); keeping last good")
            self.ready.set()
            time.sleep(REFRESH_EVERY)

    def get(self, deadline):
        self.ready.wait(max(0.0, deadline - time.monotonic()))
        return self.good


SOURCES = [
    Bridged("zai", zai_account),
    Bridged("openrouter", openrouter_account),
]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        deadline = time.monotonic() + FIRST_WAIT
        accounts = [a for a in (s.get(deadline) for s in SOURCES) if a is not None]
        body = json.dumps({"version": 1, "accounts": accounts}).encode()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # client gave up waiting; nothing to clean up

    def log_message(self, fmt, *args):
        pass  # keep the journal quiet; fetch errors log via log()


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    log(f"listening on 127.0.0.1:{PORT}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
