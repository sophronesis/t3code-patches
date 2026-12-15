---
name: Telegram Notify
description: Send a Telegram notification message or file via the send_to_telegram bot after long-running tasks complete
---

Send a Telegram notification message or file using the Bot API.

Instructions:
1. If the message is about a NixOS rebuild (contains "rebuild" or "switch"), first get the current generation number:
   `sudo nix-env --list-generations --profile /nix/var/nix/profiles/system | tail -1 | awk '{print $1}'`
   Then append "(gen N)" to the message, where N is the generation number.
2. **Primary**: use `send_to_telegram` (on PATH via stow, source at `~/.config/nixos/stow/.local/bin/send_to_telegram`). It prepends `[<host>][<project>]: ` automatically - pass the project with `-P <proj_name>` and do NOT hand-write the `[host][proj]:` prefix. Modes:
   - **Plain text**: `send_to_telegram -P <proj> "message"`
   - **File(s)**: `send_to_telegram -P <proj> -m "caption" <file> [more files...]` - each file goes as a document, caption applied to each. Telegram caps documents at 50 MB (the script skips bigger ones with a warning).
   - **Image with inline preview**: add `-p` (`sendPhoto`, falls back to document above 10 MB).
   - **stdin**: `cmd | send_to_telegram -P <proj> - -m "caption"`
   Credentials come from `~/.config/telegram/send_to_telegram.env` (falls back to `~/.claude/.env`).
3. **Fallback** - only if `send_to_telegram` is missing from PATH or exits non-zero for a reason unrelated to the payload (e.g. env file not found): run `~/.claude/send_telegram.sh`, which does a direct API call and takes the FULL message including the hand-written `[host][proj]:` prefix:
   - text: `~/.claude/send_telegram.sh "[host][proj]: message"`
   - file: `~/.claude/send_telegram.sh --file <path> "[host][proj]: caption"`
   Do not fall back on a legit failure (file too big, bad chat id) - report it instead.
4. Report whether it was sent successfully and which path was used if the fallback kicked in.

Examples:

```bash
# plain message
send_to_telegram -P myproj "tests passed (142 in 45s)"        # -> [fw16][myproj]: tests passed (142 in 45s)

# file with caption
send_to_telegram -P myproj -m "build log" /home/sph/.tmp/tmp/myproj/build.log

# wheel artifact after a packaging step
send_to_telegram -P myapp -m "wheel ready" dist/myapp-1.0-py3-none-any.whl

# a screenshot or plot, inline preview
send_to_telegram -P INS -p -m "blackout eval plot" /home/sph/.tmp/tmp/ins/eval.png

# fallback (direct API), only when send_to_telegram is unavailable
~/.claude/send_telegram.sh "[fw16][myproj]: tests passed (142 in 45s)"
~/.claude/send_telegram.sh --file build.log "[fw16][myproj]: build log"
```

Pick file mode whenever the user asks to "send X file/log/wheel/plot to telegram" or when the artifact itself is the useful thing to share; otherwise default to the plain-message form.

Send the message or file the user asked for (or the completion notice required by the global instructions after a long-running operation).
