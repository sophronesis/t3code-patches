---
name: Fork Session
description: Fork an OpenCode session via the local HTTP API - copy a session (whole or up to a message), rename the fork, optionally post a first message into it
---

Fork an OpenCode session (a full copy that diverges independently from the original) through the
local server's HTTP API.

Procedure:

1. Find the session to fork. List sessions newest-first and match by title or directory:

```bash
opencode api get /api/session | python3 -c "
import json, sys
for s in json.load(sys.stdin)['data']:
    t = s.get('time') or {}
    print(s['id'], '|', (s.get('title') or '?')[:50], '|', t.get('updated'))
" | sort -t'|' -k3 -n | tail -8
```

Titles are usually enough to identify the session (e.g. "ARM64 gz-sitl build for RP5"). The
`directory` field may be absent; check with `opencode api get /api/session/<id>` if needed.

2. Fork it. Body: `{"before": null}` forks the WHOLE session through the last message; pass a
message ID instead to fork only up to that message:

```bash
opencode api post /api/session/<SESSION_ID>/fork -d '{"before": null}'
```

The response's `.data.id` is the new session ID. It keeps the same agent/model and is independent
from the original from then on (messages in one never reach the other).

3. Rename the fork so it is easy to spot in the TUI/desktop (the fork inherits no distinct title):

```bash
opencode api patch /api/session/<NEW_ID> -d '{"title": "short descriptive title"}'
# verify:
opencode api get /api/session/<NEW_ID> | python3 -c "import json,sys; print(json.load(sys.stdin)['data']['title'])"
```

4. Optional: post a first message into the fork (it appears in the desktop app and the fork's
agent answers it):

```bash
opencode api post /api/session/<NEW_ID>/prompt -d '{"text": "test"}'
```

Gotchas:
- `opencode api get /openapi.json` truncates when piped straight into jq - save it to a file
  first (`~/.tmp/tmp/oc-openapi.json`) and parse with python.
- `GET /api/session/{id}/message` lists message parts; the session list at `GET /api/session`
  is `{"data": [...]}`.
- Forks show up in the TUI sessions list and the OpenCode desktop app under their title.
