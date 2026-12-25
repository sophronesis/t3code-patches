---
name: taskmon
description: Show a live progress pill (taskmon CLI) for any job expected to run longer than ~1-2 minutes. Use AUTOMATICALLY, without being asked, whenever you start one - especially anything launched with run_in_background or left running while you do other work - downloads and transfers (rclone, aws s3, rsync, scp, wget, curl, hf / git-lfs pulls, dataset copies), builds (nix build, nixos-rebuild, cargo, cmake), benchmarks, training runs, batch processing, remote jobs over ssh. Also use when the user asks for a progress pill / taskmon pill, including for a job that already finished.
---

`taskmon` (`~/.local/bin/taskmon`) writes job state to `~/.local/state/taskmon/<id>.json`. T3 Code and
opencode show every file there as a progress pill, so the user sees progress without asking or tailing logs.

## When

- **do it on your own** for any job you expect to take more than ~1-2 min, before or right as you start it.
  don't ask first. one pill per job.
- skip it for things that finish in under a minute, REPL pokes, unit tests.
- forgot, and the job already finished? if the user asks, add a retroactive pill (see below).

## Rules the pill UI enforces

- a running pill that gets **no update for 60 s turns stale** (amber). update at least every ~30 s.
  for jobs with no natural counter, send a heartbeat (elapsed seconds).
- `taskmon watch <id> -` (stdin) only writes when a **new** token arrives (same token twice = no refresh, no
  timer). so a producer must emit a changing token at least every ~45 s, e.g. rclone `--stats 10s`. if its lines
  come slower than that, use the `tm_run` heartbeat instead (or wrap the producer so it prints more often).
- finished pills (done/fail) **hide after 5 min**, so always close with `done` or `fail`, never leave one running.
- **use a fresh id per run** (known bug: reusing the id of a finished job carries over its old start time, so
  elapsed and ETA come out wrong). short kebab-case: `my-dataset-dl`, `myapp-bench-pi5`,
  `nixos-rebuild-fw16-gen226`.

## CLI

```bash
taskmon <id> <cur>[/<tot>][%] [detail] [-l LABEL] [-u UNIT]   # upsert progress (creates the pill)
taskmon <id> inc [N] [detail]                                  # bump current
taskmon <id> done|fail [detail]                                # close
taskmon <id> rm                                                # remove
taskmon <id>                                                   # show state
taskmon watch <id> <file|-> [--bg] [--total N|--cur] [-l LABEL] [-u UNIT] [-i SEC]
#   follows lines like "42% detail", "3/8 detail", "done", "fail reason"; exits on 100% or done/fail
```

## Recipes (all tested)

### rclone copy / sync (percent + speed + ETA from rclone's own stats)

```bash
ID=my-dataset-dl
{ rclone copy "$SRC" "$DST" --transfers 8 --stats 10s --stats-one-line --stats-log-level NOTICE 2>&1
  rc=$?; [ $rc -eq 0 ] && echo done || echo "fail rclone exit $rc"; } \
  | tee "$LOG" \
  | sed -u -n -E 's/.*NOTICE: +(.*), ([0-9]+)%, (.*)/\2% \1, \3/p; /^(done|fail)/p' \
  | taskmon watch "$ID" - -l "my-dataset download (rclone)"
```

### rsync

```bash
{ rsync -a --info=progress2 "$SRC" "$DST"; rc=$?; [ $rc -eq 0 ] && echo done || echo "fail rsync exit $rc"; } \
  | stdbuf -oL tr '\r' '\n' \
  | sed -u -n -E 's/^ *([0-9,.]+)B? +([0-9]+)% +([^ ]+) +([0-9:]+).*/\2% \1 bytes, \3, ETA \4/p; /^(done|fail)/p' \
  | taskmon watch "$ID" - -l "rsync to $HOST"
```

### any command with no progress output (builds, benchmarks, ssh jobs): heartbeat + done/fail

```bash
tm_run() { # tm_run ID LABEL cmd args...   -> pill counts elapsed seconds, closes with the exit status
  local id=$1 label=$2; shift 2; local t0=$SECONDS
  taskmon "$id" 0 -u s -l "$label" "starting" >/dev/null
  "$@" & local pid=$!
  while kill -0 "$pid" 2>/dev/null; do taskmon "$id" $((SECONDS - t0)) -u s "running" >/dev/null; sleep 15; done
  if wait "$pid"; then taskmon "$id" done "took $((SECONDS - t0))s"
  else local rc=$?; taskmon "$id" fail "exit $rc after $((SECONDS - t0))s"; fi
}
tm_run myapp-pi-build "cargo build on pi5" ssh pi5 'cd proj && cargo build --release'
```

if you know the expected duration, use it as the total (`taskmon "$id" $el/$expected -u s`) and the pill gets an ETA.

### remote jobs over ssh

the pill lives on *this* machine, so pipe the remote output into a local `taskmon watch` (or wrap the ssh
call in `tm_run`). don't run taskmon on the remote host.

### countable loops in your own scripts

```bash
taskmon "$ID" "0/$N" -l "label"
for i in $(seq 1 "$N"); do work "$i"; taskmon "$ID" "$i/$N" >/dev/null; done
taskmon "$ID" done
```

```python
import subprocess
def tm(*a): subprocess.run(["taskmon", *map(str, a)], stdout=subprocess.DEVNULL, check=False)
tm(ID, f"0/{n}", "-l", "label")
try:
    for i, x in enumerate(items, 1):
        work(x)
        if i % 10 == 0 or i == n:   # throttle, but stay under the 60 s stale limit
            tm(ID, f"{i}/{n}")
    tm(ID, "done")
except BaseException as e:
    tm(ID, "fail", repr(e)[:120]); raise
```

### retroactive pill for a job that already finished

```bash
taskmon my-dataset-dl 3.13/3.13 -u GiB -l "my-dataset download (rclone)" "147 files -> data/"
taskmon my-dataset-dl done "147 files, 3.13 GiB, 05:27-05:29 (~20 MiB/s)"
```

## Never

- let taskmon break the real job. pipe-watchers die with the pipe, and heartbeat calls go to `>/dev/null`
- put secrets in labels or details (they land in plain JSON on disk)
