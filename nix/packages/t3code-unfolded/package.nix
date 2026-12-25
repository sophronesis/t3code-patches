# Standalone mirror of ~/.config/nixos/packages/t3code-unfolded/package.nix.
# t3code with finished runs left unfolded in the chat timeline.
#
# upstream folds every completed run into one "Worked for Xm" row (only the
# final reply stays visible) and has no setting for it - toolCallVisibility
# only filters tool calls. unfold-runs.patch short-circuits the fold builder,
# so every thought, command and tool call of a run stays listed after it ends.
# work groups inside a run (normally one row with only the latest step) also
# start expanded; clicking one collapses it.
#
# usage-bars.patch - subscription limits as bars everywhere:
#   * Usage -> Limits: http quota accounts (t3-quota-bridge: z.ai, openrouter)
#     get the same big pooled bars as codex/claude instead of the text card
#   * thread details card: EVERY subscription at once (native providers +
#     bridge accounts), grouped per provider, as small copies of the big bars
#   * http quota accounts may set accentColor (#rrggbb) and iconDriver (logo),
#     and their windows keep windowDurationMins (pace tick)
#
# taskmon-bars.patch - "Tasks" item in the thread details card: progress bars
# for the jobs in ~/.local/state/taskmon (the opencode taskmon pill's status
# files, written by the `taskmon` helper), read by a new `taskmon.list`
# server rpc with rate / ETA / stale like the opencode plugin.
#
# safeguard-fallback.patch - when a claude run settles on a safeguards
# violation, a server worker re-dispatches the turn on
# `safeguardFallbackModelSelection` (settings.json), switching the thread's
# provider exactly like a manual model-picker switch + continue. one retry
# per run, claude driver only (kind `claudeAgent`). null (default) = off.
#
# mcp-origin.patch - mcp tool rows name their server in a darker gray after the
# tool: "Sessions Search (tardigrade)". T3's own mcp tools read "(t3-code)".
#
# patches are applied to the SOURCE and the whole app is rebuilt (not sed on
# the minified client dist): the desktop app's libexec/t3code/apps/server is a
# symlink into the UNWRAPPED out, so dist hacks never reach the desktop
# window. one source build gives $out and $desktop together. costs a local
# pnpm build (several minutes) on every llm-agents t3code bump; pnpmDeps stays
# the upstream FOD (patches don't touch the lock). if a patch stops applying
# after a bump, rebase it on the new tag.
#
# the desktop app must be fully quit + restarted to pick up a new build; a
# browser tab on `t3` needs a hard reload (ctrl+shift+r).
{
  # t3code from numtide's daily-rebuilt llm-agents.nix flake:
  #   t3code = inputs.llm-agents.packages.${system}.t3code;
  t3code,
  # the opencode CLI that goes into t3's provider PATH instead of
  # llm-agents' bundled one (so the embedded opencode providers use YOUR
  # opencode build + global config):
  opencode,
}:

let
  patched = t3code.unwrapped.overrideAttrs (old: {
    pname = "t3code-unwrapped-unfolded";
    patches = (old.patches or [ ]) ++ [
      ./../../../patches/unfold-runs.patch
      ./../../../patches/usage-bars.patch
      ./../../../patches/taskmon-bars.patch
      ./../../../patches/safeguard-fallback.patch
      ./../../../patches/mcp-origin.patch
    ];
  });
in
t3code.override {
  t3code-unwrapped = patched;
  inherit opencode;
}
