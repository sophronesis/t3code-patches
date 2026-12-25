## Long-running jobs - taskmon pill

Any job expected to run longer than ~1-2 minutes (downloads/transfers, builds, benchmarks, training, batch processing,
remote ssh runs, anything started with run_in_background) gets a progress pill via the `taskmon` CLI - do it
automatically, without being asked. Load the **taskmon** skill for the recipes (rclone/rsync progress, heartbeat
wrapper with done/fail, retroactive pills). Update at least every ~30 s (pills go stale after 60 s) and always close
with `done` or `fail`.
