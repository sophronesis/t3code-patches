# t3code - full install guide

Prototype replication guide for the whole T3 Code desktop setup on fw16
(NixOS). Order matters: build the patched app first, drop configs second,
then the opencode side its embedded providers share.

## 1. core app + source patches

The app comes from numtide's daily-rebuilt [llm-agents.nix](https://github.com/numtide/llm-agents.nix)
flake input, patched at the SOURCE (not the dist - the desktop app's
`libexec/t3code/apps/server` is a symlink into the UNWRAPPED out, so dist
hacks never reach the desktop window; one source build gives `$out` and
`$desktop` together):

```nix
# flake.nix
inputs.llm-agents.url = "github:numtide/llm-agents.nix";

# module wiring
t3code-local = pkgs.callPackage /path/to/t3code-patches/nix/packages/t3code-unfolded/package.nix {
  t3code = inputs.llm-agents.packages.${system}.t3code;
  opencode = <your opencode CLI>;   # goes into t3's provider PATH
};
```

install both outputs:

```nix
environment.systemPackages = [ t3code-local t3code-local.desktop ];
```

- `t3code-local` - the server/CLI
- `t3code-local.desktop` - the electron app (`t3code-desktop` + "T3 Code (Beta)"
  desktop entry). has its own wrapper (provider PATH, telemetry off) and its
  own bundled apps/server copy - the unfold patch does NOT apply inside the
  desktop window unless you take the desktop output from the SAME patched
  build (that is what `t3code.override { t3code-unwrapped = patched; }`
  achieves).

Costs a local pnpm build (~3-5 min) on every llm-agents t3code bump. If a
patch stops applying, rebase it on the new tag - work on a git checkout of
the t3code source, regenerate with `git diff <parent> HEAD` behind the
descriptive header. Syntax-check TSX with
`nix run nixpkgs#esbuild -- --loader:.tsx=tsx <file>`.

Smoke-test a build without touching the desktop app:

```sh
TASKMON_DIR=~/.local/state/taskmon $out/bin/t3 --port 3799 --host 127.0.0.1 \
  --base-dir /tmp/t3-test --no-browser --auto-bootstrap-project-from-cwd /tmp/t3-test
```

open the logged `pairingUrl` in a browser tab (thread details toggle =
`button[aria-label="Toggle thread details panel"]`).

**Restart discipline:** restarting the app kills any agent session running
inside it - fully quit + restart only when nothing is running; a browser tab
on `t3` needs ctrl+shift+r afterwards (hashed chunks are cached immutable).

## 2. app config (`~/.t3/userdata/`)

Copy from [`t3/`](t3/), then `chmod 600` the private ones:

| file | what |
|------|------|
| `settings.json` | server settings, watched live: favorites, per-provider model prefs (hidden models), **providerInstances** (the 4 embedded opencode providers), usageLimitSources (t3-quota-bridge http endpoint), backgroundActivity profile, idleCompaction, defaultTheme |
| `client-settings.json` | UI: fonts, diff layout, voice devices, confirmations, panel animation 0ms |
| `desktop-settings.json` | window bounds, `serverExposureMode: network-accessible`, tailscale serve on |
| `keybindings.json` | keybindings |
| `themes/telegram-blue.json` | the telegram-blue theme (user bubbles via `--message-surface` token clone of t3-chat dark) |

Theme notes: published themes live in `~/.t3/userdata/themes/<id>.json`;
authoring format is `id, name, appearance, colors, variants{light|dark}, css`.
`t3 theme set telegram-blue` switches; `t3 theme show/clear` to inspect/undo.

Do NOT copy `secrets/`, `service.json`, `opencode-servers/`,
`provider-processes/`, `statev2.sqlite*` - secrets and runtime state,
recreated on first run.

## 3. embedded opencode providers

t3code does not ship its own model plumbing for these - it spawns the real
opencode CLI four times as provider instances, all pointing at
`/run/current-system/sw/bin/opencode`:

| instance id | display | accent |
|-------------|---------|--------|
| `opencode` | Zai | #1b00ff |
| `opencode_2` | Qwen | #eb6425 |
| `opencode_3` | OpenRouter | #61eb25 |
| `opencode_local` | Local | #5e006e |

(all four share ONE global opencode config, so the provider list inside each
instance comes from `~/.config/opencode/opencode.json`; instances just give
different names/colors per usage context)

## 4. opencode side (`~/.config/opencode/`)

Copy from [`opencode/`](opencode/). This is the standard opencode global
config that the embedded providers (and any standalone `opencode` TUI)
consume:

- `opencode.json` - custom openai-compatible providers (oven via tailnet
  litellm, jimmy chat proxy, llama.cpp local :8012, strata :8013), MCP
  servers (nixos, playwright, mermaid, claudecodebrowser, ghidra, pyrokinesis,
  youtrack - token via `{file:...}` indirection, never inline), LSP servers
  (nixd, pyright, lua-ls, marksman, all via `nix shell nixpkgs#...`),
  the five plugins by absolute path, memory-extract/dream agent model pins,
  `experimental.full_codemode: true`
- `AGENTS.md` - global agent instructions (timestamps discipline, taskmon,
  memory recall/save rules, nixpkgs workflow, writing style, confidence
  scores)
- `command/*.md` - slash commands (glm_quota, openrouter_usage)
- `skills/*.md` - 11 skills (telegram family, taskmon, fork-session,
  ask-claude, chat-images, pirate-paper, progressista, update-nixpkgs-stats,
  check-openrouter-usage)

### plugins referenced by opencode.json

Each is its own repo, cloned to `~/projects/<name>` (or edit the paths):

| plugin | repo |
|--------|------|
| opencode-claude-memory | opencode-claude-memory (~/projects, not on github) (also mirrored in opencode-desktop-patches/plugins/) |
| opencode-zai-quota | local (mirrored in opencode-desktop-patches/plugins/opencode-zai-quota) |
| opencode-taskmon | local (mirrored in opencode-desktop-patches/plugins/opencode-taskmon) |
| opencode-plugin-peers | opencode-plugin-peers - ~/projects, branch v2-port (not on github) |
| opencode-tardigrade | opencode-tardigrade - ~/projects, [github](https://github.com/sophronesis/opencode-tardigrade) (raw session-log memory) |

## 5. dependencies outside this repo

The patched UI assumes these exist:

- **taskmon helper** - `~/.local/bin/taskmon` (from opencode-taskmon
  scripts/), writes `~/.local/state/taskmon/<id>.json`; feeds both the
  opencode pill and the t3 thread-details Tasks bars
- **t3-quota-bridge** - nixos module `modules/t3-quota-bridge.nix` + .py
  (nixos config), serves `http://127.0.0.1:8747/quota`; `usageLimitSources`
  in settings.json points at it, usage-bars.patch renders it as bars
- **nix** on PATH for the MCP/LSP launchers (`nix run nixpkgs#...`)
- a chromium binary for the mermaid MCP (`PUPPETEER_EXECUTABLE_PATH`)

## 6. keeping in sync

- canonical nix packaging: `packages/t3code-unfolded/` in the nixos config -
  edit THERE, then re-copy here with the patch paths adjusted (`../../../patches/`)
- t3/opencode configs: these files ARE the live config locations' contents -
  re-copy after meaningful changes (settings.json is rewritten by the app on
  every toggle; only snapshot deliberately)
- patches: rebased on llm-agents bumps in the nixos config first, then copied
