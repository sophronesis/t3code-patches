# t3code-patches

Source patches against the [T3 Code](https://github.com/numtide/llm-agents.nix)
(t3code) daily builds, plus everything needed to replicate the full desktop
setup on a fresh machine - see [INSTALL.md](INSTALL.md) for the complete
install guide. Base: t3code **0.1.18** (llm-agents `t3code` as of
**2026-12-26**; patches rebase on every bump). Apply from the monorepo root:

```sh
git apply --check patches/unfold-runs.patch   # verify first
git apply patches/unfold-runs.patch
git apply patches/usage-bars.patch
git apply patches/taskmon-bars.patch
git apply patches/safeguard-fallback.patch
git apply patches/mcp-origin.patch
```

or let nix do it: [`nix/packages/t3code-unfolded/package.nix`](nix/packages/t3code-unfolded/package.nix)
injects all five into `t3code.unwrapped.patches` and rebuilds from source.
Canonical source of truth for the nix packaging is
`packages/t3code-unfolded/` in the nixos config (~/.config/nixos, not on github);
this repo mirrors it with patch paths adjusted.

## unfold-runs.patch

<img src="images/unfold-runs.png" width="850" alt="the same finished run without the patch (one folded row) and with it (every step listed)">

Upstream folds every completed run into one "Worked for Xm" row - only the
final reply stays visible, and there is no setting for it
(`toolCallVisibility` only filters tool calls). This patch short-circuits the
fold builder: every thought, command and tool call of a run stays listed after
it ends, and work groups inside a run start expanded (clicking one collapses
it).

- file: `packages/session-ui/src/components/message-timeline.tsx` (fold builder)

## usage-bars.patch

<img src="images/usage-bars.png" width="300" alt="thread details card with small usage bars for every subscription">

Subscription limits as bars everywhere:

- **Usage -> Limits**: http quota accounts (fed by a local
  [t3-quota-bridge](#related-outside-this-repo) endpoint serving z.ai +
  OpenRouter) get the same big pooled bars as codex/claude, instead of the
  text card
- **thread details card**: EVERY subscription at once (native providers +
  bridge accounts) as small bars grouped per provider
- http quota accounts may set `accentColor` (#rrggbb) and `iconDriver`
  (logo), and their windows keep `windowDurationMins` (pace tick)
- a pool with a single account is titled with that account's own name (the
  provider's display name in settings), so two logins of one provider can be
  told apart
- drops the ClaudeDriver capabilities-probe TTL 5min -> 30s so claude bars
  follow the 60s provider health refresh
- the small bars follow upstream's "Show usage consumed" setting like the big
  ones, and upstream's set-up row stays above them while the thread's provider
  still needs permission to read its sign-in (`needsUsageAccess`; both new in
  0.1.16)

- files: `packages/server/src/...` (HttpQuotaAccount), client usage/limits UI

## taskmon-bars.patch

<img src="images/taskmon-bars.png" width="300" alt="tasks block with running, stale, failed and finished jobs">

"Tasks" block in the thread details card (default-visible, last by default
below Context window and Machine load, movable like the other blocks):
progress bars for long-running jobs tracked by the
opencode-taskmon (~/projects, not on github) pill -
bars are read from `~/.local/state/taskmon/*.json` via a new `taskmon.list`
server RPC (rate / ETA / stale, refreshed every 2.5s).

The block only shows up once a job writes such a file. To make claude code do
that on its own for every long job, do at least one of these:

- add the contents of [`claude/taskmon.md`](claude/taskmon.md) to your
  `~/.claude/CLAUDE.md`
- add it as a skill: copy [`claude/skills/taskmon/`](claude/skills/taskmon)
  to `~/.claude/skills/taskmon/`

Both is best: the text in `taskmon.md` sends claude to the skill for the
recipes. Either way the `taskmon` CLI has to be on PATH, see
[INSTALL.md](INSTALL.md#5-taskmon-plugin--cli).

- new server RPC: contracts `taskmon.ts` + `apps/server/src/taskmon.ts`;
  a new RPC must also go into the two exhaustive maps
  `RpcAuthorization.ts` (RPC_REQUIRED_SCOPES) and `RpcInstrumentation.ts`
- client: `serverEnvironment.taskmonList` + thread-details items
- item id `taskmon`, component `ThreadDetailsTaskmon.tsx`: 0.1.16 took
  `tasks` / `ThreadDetailsTasks.tsx` for the agent's own task list

## safeguard-fallback.patch

<img src="images/safeguard-fallback.png" width="700" alt="a safeguards error, the context handoff to the fallback model and the automatic continue message">

When a claude (opus) run settles on a safeguards violation, a server worker
automatically re-dispatches the turn on a fallback model - the same thing as
a manual model-picker switch + continue, with the provider context handoff.
Configured via `~/.t3/userdata/settings.json` (watched live, null = off):

```json
"safeguardFallbackModelSelection": {
  "instanceId": "opencode",
  "model": "zai-coding-plan/glm-5.3-flash"
}
```

- the claude CLI surfaces the flag as terminal error text ("API Error: 400
  Request rejected by a safeguard." / "safeguards flagged this message");
  the worker matches `/safeguard/i` on the run's ROOT provider failure only
  (assistant text never lands in error items)
- deterministic command/message ids (`safeguard-resume:<threadId>:<runId>`)
  collapse the run-failed and error-item event triggers into one dispatch
- guards keep it one-shot and claude-only: latest executed run of a live,
  non-delegated thread, failure class != usage_limit (the existing
  usage-limit auto-resume owns that loop), driver kind == `claudeAgent`,
  fallback != the thread's current selection - the fallback provider's own
  refusals never cascade
- usage-limit pause/resume is untouched; polite in-text refusals don't fire
  it (no failure is recorded for them)

- files: `apps/server/src/orchestration-v2/SafeguardFallbackWorker.ts` (+ pure
  helpers in `safeguardFallback.ts`, tests in `SafeguardFallbackWorker.test.ts`,
  wiring in `runtimeLayer.ts`), settings field in `packages/contracts/src/settings.ts`

## mcp-origin.patch

<img src="images/mcp-origin.png" width="620" alt="tool rows with the mcp server in brackets after the tool name">

MCP tool rows in the chat timeline name the server they come from, in a darker
gray after the tool: `Sessions Search (tardigrade)` instead of
`Sessions Search`. Finished rows and the live row both.

- the name is the `toolSource.name` stored with the call, so older threads show
  it too; only `mcp:` sources count (codex's browser / computer use sources are
  not servers)
- T3's own MCP tools are stored without a source and read `(t3-code)`
- a row that is too narrow cuts the title, not the server name
- the bracket sits outside the live row's shine span, otherwise the gradient
  would paint over the dimmer color

- files: `TimelineWorkEntryRow.tsx`, `TimelineWorkEntryRow.logic.ts` and
  `TimelineWorkGroupRows.tsx` in `apps/web/src/components/chat/`

## repo layout

```
patches/                      the five source patches (canonical: nixos config packages/t3code-unfolded/)
nix/packages/t3code-unfolded/ standalone nix package wrapping llm-agents t3code with the patches
images/                       screenshots for this README
t3/                           drop-in ~/.t3/userdata config (settings, keybindings, theme)
opencode/                     drop-in ~/.config/opencode config - the GLOBAL opencode
                              config that t3code's four embedded opencode providers share
                              (custom providers, MCP servers, LSP, plugins, agents)
claude/taskmon.md             the taskmon block of ~/.claude/CLAUDE.md - tells claude code to
                              put a progress pill on every long job
claude/skills/taskmon/        the claude code taskmon skill that block points to (recipes for
                              rclone, rsync, builds, ssh jobs and loops)
plugins/opencode-taskmon/     full opencode-taskmon plugin source + the `taskmon` CLI
                              (canonical: ~/projects/opencode-taskmon, mirrored in
                              opencode-desktop-patches/plugins/ too)
t3-quota-bridge/              nixos module + python bridge feeding z.ai/OpenRouter
                              quotas to the usage-bars patch (canonical: nixos config modules/)
```

## what is deliberately NOT here

- `~/.t3/userdata/secrets/` (provider keys), `service.json` (server password)
- runtime state: `opencode-servers/`, `provider-processes/`, sqlite/statev2, logs, caches
- the other four [opencode plugin sources](https://github.com/sophronesis/opencode-desktop-patches)
  (claude-memory, zai-quota, peers, tardigrade) - they live in their
  own repos and are referenced from `opencode/opencode.json` by path
  (opencode-taskmon is bundled here, see plugins/)

Sanitized for public: personal infrastructure identifiers (LAN/tailnet
IPs, tailnet controller names, personal domains, real names) are replaced
with `<...>` placeholders; the config shape is unchanged. Re-add your own
values when replicating.
