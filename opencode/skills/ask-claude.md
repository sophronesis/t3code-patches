---
name: Ask Claude
description: Delegate a subtask to Claude Code CLI (claude -p) as a one-shot subagent - second opinion, hard debugging, patch drafting. Use when stuck after attempts, when a second model would help, or when the user says ask/consult claude.
---

# one-shot claude subagent

Run Claude Code CLI headlessly as a subagent and get its final answer back on stdout.
It shares this machine (same fs, same user) but treat its KNOWLEDGE as if it were on
another machine: it starts with zero context about the project, the repo layout, or
why you are asking. Everything it needs goes into the prompt.

## the invocation

```bash
cd /abs/path/to/project && claude -p --safe-mode <<'EOF'
<self-contained prompt, see contract below>
EOF
```

- `-p` - headless print mode: runs to completion, prints the final answer, exits
- `--safe-mode` - strips CLAUDE.md / plugins / skills / hooks / MCP servers: clean
  slate, ~5x cheaper per call. NEVER use `--bare` instead - auth here is OAuth and
  bare mode ignores it ("Not logged in")
- stdin heredoc for the prompt - no shell-quoting hell
- plain text out. Add `--output-format json` when you need cost / session id /
  error flag (v2.1.331 returns an ARRAY of events, result is the last element):

```bash
claude -p --safe-mode --output-format json "$PROMPT" | jq -r '
  (if type == "array" then last else . end) as $r |
  "result:\n\($r.result)\n\ncost=$\($r.total_cost_usd) turns=\($r.num_turns) error=\($r.is_error) session=\($r.session_id)"'
```

## the foreign-machine contract

claude discovers nothing on its own - if the prompt omits it, it does not exist.
Build every prompt from four blocks:

1. **environment** - NixOS, user, host, relevant tool versions, `#!/usr/bin/env bash`
   (never hardcoded /bin paths), what package manager / repo layout applies
2. **project** - absolute path of the working dir, what the repo is, key file paths,
   and paste the relevant excerpts INTO the prompt (file contents it must reason about)
3. **task** - the exact deliverable, plus scope fence: "work only inside <dir>",
   "do not explore beyond the given files"
4. **output contract** - what to print back and ONLY that ("print only the final
   diff", "answer in max 20 lines", "end with CONFIRMED or FAILED")

If the user's /ask-claude argument is the subtask, wrap it in these blocks - do not
forward it raw.

## permissions - what headless claude can do

The global claude allowlist makes `-p` mode effectively READ-ONLY: Read, Grep, Glob,
WebFetch, WebSearch, and read-only bash (git status/log/diff/show, ls, cat, head,
tail, wc, which, pwd, date, echo, nix eval/show). Edit/Write and mutating bash are
denied with no prompt in -p mode (they land in `permission_denials[]` in json output).

- default (preferred): claude reads, analyzes, reports back text - you apply changes
- it genuinely needs to write: add `--dangerously-skip-permissions` consciously,
  scoped tight via `cd` + `--add-dir <extra-dirs>`

## follow-ups

- `--resume <session_id>` continues a finished session with full context - cheaper
  than re-pasting everything (session_id comes from the json output)
- `-c` continues the most recent session in that cwd

## cost and runtime

- auth is OAuth = anthropic SUBSCRIPTION, not API billing: the $ figures in json
  output are informational list-price accounting only. What is actually consumed is
  the plan's 5-hour + weekly rate-limit windows (visible as rate_limit_event in
  json output). When the window is empty, calls fail with is_error=true - retry
  after reset or switch to sonnet, there is no surprise billing (overage rejected)
- idle overhead per call: ~$0.03 (sonnet) / ~$0.07 (opus). Real subtasks with 10-30
  tool turns cost roughly $0.3-3 on opus - and burn the 5h window proportionally,
  so sonnet is the default for bulk/mechanical work
- default model comes from claude settings (opus, 1M ctx); pass `--model sonnet` for
  mechanical or bulk work
- trivial call is 8-11 s; real subtasks run minutes
- shell tool: pass timeout 300000+ ms for anything real
- expected >30 s: register a taskmon job BEFORE launching (global rule), close it
  after; or run the shell in background

## when to use, when not

use it: GLM stuck after real attempts, second opinion on a diagnosis, a heavy but
self-contained subtask (draft a patch, review a big diff, analyze a huge log),
independent verification of a conclusion.
not for: trivial stuff (local is faster), anything needing your opencode session
memory/tools, drafting nixpkgs PR or issue text (user writes those personally).

## aftercare

claude's answer is a consultant's report, not ground truth: verify it yourself
(run the commands, apply and build) before acting on it. It shares your filesystem -
"foreign machine" is a knowledge-level fiction, so never hand it destructive
commands casually.
