---
name: Progressista
description: Wire long-running tasks into the progressista dashboard (RETIRED server - kept in case it comes back; manual invocation only)
disable-model-invocation: true
---

Wire long-running tasks into the progressista dashboard at https://prog.sophronesis.dev/static/index.html so progress is visible without tailing logs.

**NOTE**: progressista was decommissioned 2026-07-25 (service + vhost commented out in nixos hosts/do_server/site.nix). Do not use this skill unless the user explicitly asks for it or the service comes back.

## When to use

Reach for this on any task expected to take more than ~2 minutes: scrapes, downloads, batch processing, training runs, slow builds, large transfers, mass-renames. Skip for sub-2-minute tasks, REPL exploration, tests, and cases where the user is staring at the terminal anyway. Ask before instrumenting if intent is unclear.

## Server + conventions

- **Endpoint:** `https://prog.sophronesis.dev/progress` (POST JSON updates)
- **Dashboard:** `https://prog.sophronesis.dev/static/index.html`
- **Task ID format:** `<host>:<project>:<descriptive-name>` e.g. `fw16:scraper:reddit-pages`, `do:backup:libvirt-images`. Stable IDs let re-runs continue the same dashboard row.

## Python scripts

Use the SafeTqdm wrapper at `~/.claude/progressista/progressista_safe.py` - drop-in tqdm replacement that ALSO reports `failed` on crash/SIGTERM/exception (vanilla `RemoteTqdm` from progressista leaves tasks stuck in 'update' on crash). If `progressista` itself isn't installed, see `~/.claude/progressista/INSTALL.md` for a one-liner via uv/pip.

```python
import os, sys
sys.path.insert(0, os.path.expanduser("~/.claude/progressista"))
from progressista_safe import SafeTqdm

for item in SafeTqdm(items, desc="processing",
                     server_url="https://prog.sophronesis.dev/progress",
                     task_id="fw16:myproject:my-task"):
    do_work(item)
```

If progressista isn't installed in the script's environment, fall back to the raw HTTP API below - never let progressista break the actual work.

### Nested loops (outer + inner pattern)

The dashboard supports nested progress bars: a single parent card with child loops shown inside, expandable. Wire it by passing `meta={"parent_id": <parent_task_id>}` on each child:

```python
from progressista_safe import SafeTqdm

PARENT = "fw16:scraper:overall"
URL = "https://prog.sophronesis.dev/progress"

with SafeTqdm(range(3), desc="outer", server_url=URL,
              task_id=PARENT, unit="iter") as outer_bar:
    for i in outer_bar:
        with SafeTqdm(range(10), desc=f"phase {i}", server_url=URL,
                      task_id=f"fw16:scraper:phase-{i}", unit="step",
                      meta={"parent_id": PARENT}) as inner_bar:
            for j in inner_bar:
                do_work(i, j)
```

Dashboard behavior:
- Single parent card visible by default; collapsed view shows the currently-active inner loop as a preview
- Click the `▶` toggle to expand; all children appear inline as compact rows
- Children sorted by activity DESC while parent runs (newest at top); reversed to chronological ASC when parent closes
- Discarding the parent card cascades to all children
- Use distinct task_ids per inner iteration so the dashboard preserves history (don't reuse the same id for each outer loop's inner pass)

## Bash scripts

POST to `/progress` via curl. Wrap as functions, source from a script:

```bash
SERVER=https://prog.sophronesis.dev/progress
TID="$(hostname):myproj:task-name"

post() { curl -fsS -X POST "$SERVER" -H 'Content-Type: application/json' -d "$1" >/dev/null; }
post "{\"task_id\":\"$TID\",\"n\":0,\"total\":100,\"desc\":\"my task\",\"status\":\"update\"}"

for i in $(seq 1 100); do
    do_work
    post "{\"task_id\":\"$TID\",\"n\":$i,\"total\":100,\"status\":\"update\"}"
done

trap 'post "{\"task_id\":\"$TID\",\"status\":\"failed\",\"desc\":\"trap\"}"' ERR
post "{\"task_id\":\"$TID\",\"status\":\"close\"}"
```

For nested loops in bash, set `meta.parent_id`:

```bash
post "{\"task_id\":\"$TID:inner-$i\",\"n\":0,\"total\":10,\"status\":\"update\",\"meta\":{\"parent_id\":\"$TID\"}}"
```

## Other languages / generic HTTP

Same shape as bash. Schema:

```
POST https://prog.sophronesis.dev/progress
Content-Type: application/json
{
  "task_id": "host:project:name",      // stable ID, becomes the dashboard row
  "n": 42,                              // current count (or seconds, or bytes)
  "total": 100,                         // optional total - shows ratio + ETA
  "desc": "free-form message",          // shows next to the bar; update to reflect phase
  "unit": "items",                      // optional, shown after "X / total"
  "status": "update",                   // "update" while running, "close" on success, "failed" on error
  "meta": {"parent_id": "host:proj:outer"}  // optional, nests this task under another
}
```

## When the work isn't naturally countable

Pick the best proxy for n/total:
- **time-based:** total = expected seconds, update n every second with elapsed. ETA computed automatically.
- **phase-based:** total = number of known phases, update n as each phase begins; put phase name in `desc`.
- **byte-based:** total = expected bytes, update n with bytes-so-far (downloads, transfers).
- **heartbeat-only:** omit `total`, just send updates with status=update + desc reflecting current state. Bar shows "X (no total)" but at least it's visible and not flagged stale.

When the work could fail without graceful exit (kill, OOM, network drop), use SafeTqdm for Python or `trap` for bash so the dashboard records `failed` instead of leaving the task hanging in 'update'.

## Verifying integration

After wiring, check the task appears at https://prog.sophronesis.dev/static/index.html within a few seconds of the script starting. Confirm progress ticks. Confirm final status is `close` (green Completed section) on success or `failed` (red) on error.
