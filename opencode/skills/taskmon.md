---
name: taskmon
description: Publish long-running job progress to the opencode taskmon pill - one-call upsert CLI and a file watcher for transfers/pipelines. Use when wiring any command or script expected to run longer than ~30 s.
---

Wire long-running jobs into the taskmon pill (`~/.local/bin/taskmon`, state in `~/.local/state/taskmon/<id>.json`). One call upserts: the label defaults to the id, the unit defaults to iterations (`it`). A job without updates for 60 s auto-marks "stale", so update at least once a second while it runs, and ALWAYS close it (`done`/`fail`) when it ends - `rm` is only for abandoned jobs.

## CLI - one call upserts

```bash
taskmon <id> <cur>[/<tot>][%] [detail]   # set progress (task auto-created)
taskmon <id> inc [N] [detail]            # bump current (default 1)
taskmon <id> done|fail [detail]          # close the job
taskmon <id> rm                          # remove (abandoned jobs only)
taskmon <id> stop                        # kill its --bg watcher
taskmon <id>                             # show state json
```

- verb-first also works: `taskmon done <id> [detail]`
- token forms: `3` (current), `3/8` (current/total), `42%` (pct, total=100), `done`, `fail`
- `<tot> 0` = unknown total - pill falls back to rate + elapsed
- unit is sticky per job; pass `-u B` for bytes, `-u %`-style units otherwise; `TASKMON_UNIT` env overrides the default
- `-l "label"` only if the id is too cryptic for the pill - default is the id, don't pass both

## Watcher - producer writes a file, taskmon follows

For transfers/pipelines you can't instrument: run the producer with a progress sidecar file, point the watcher at it, done.

```bash
taskmon watch <id> <file> [--bg] [--cur|--total N] [-u UNIT] [-i SEC] [--keep]
taskmon watch <id> -          # read stdin lines instead of a file
```

- recognized per line: `42%` (pct) - `3/8` (cur/total) - bare number (pct unless `--total N` given, then raw current) - `done|fail|error` word - anything after the first token becomes the detail
- watcher exits on 100%, a done/fail word, or the file's removal; `--keep` watches past 100%
- task is created immediately (`watching <file>`), so a dead watcher shows up as stale instead of silently missing
- `--bg` daemonizes (pidfile `<id>.watch.pid`), `taskmon <id> stop` kills it
- `-i SEC` poll interval, default 1 s

### transfer example (pct sidecar)

```bash
# producer: rsync -> full log; sidecar reader pipes the last % token
taskmon watch card-sync /tmp/opencode/card.pct --bg &
rsync -a --info=progress2 src/ dst/ > /tmp/opencode/card.log 2>&1
# sidecar producer (touch first! tail -f dies on a missing file, use tail -F):
tail -F /tmp/opencode/card.log | stdbuf -oL tr '\r' '\n' \
  | stdbuf -oL awk '/%/{print $2; fflush()}' > /tmp/opencode/card.pct
```

- the log file is your full progress record; the sidecar only carries tokens
- `taskmon card-sync stop` only if the producer died before 100%

### stage pipeline example

```bash
taskmon kiri-bench 0/3 && \
echo "=== [1/3] warmup ===" && warmup.sh && taskmon kiri-bench 1/3 "warmup" && \
echo "=== [2/3] lifecycle ===" && bench.py && taskmon kiri-bench 2/3 "lifecycle" && \
echo "=== [3/3] exec ===" && exec_bench.py && \
taskmon kiri-bench done "3/3 stages complete" \
  || taskmon kiri-bench fail "check stage output above"
```

## Rules

- `<id>`: short unique slug (`fp6-rebuild`, `nixpkgs-vet`) - reuse it across all updates of that job
- create the job BEFORE launching the command, update DURING, close AFTER
- print a stage marker (`echo "=== [2/3] lifecycle ==="`) between updates so a dead command shows which stage died
- verify: `taskmon list` (running + failed), `-a` for everything
