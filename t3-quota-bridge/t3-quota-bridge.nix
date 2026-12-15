{ config, pkgs, lib, ... }:
let
  cfg = config.nyx.t3-quota-bridge;

  # python bridge: polls z.ai's quota endpoint (raw API key from opencode's
  # opencode.db, integration zai-coding-plan) and OpenRouter's key endpoint
  # (key from the same db, integration openrouter, falling back to the ccr
  # config) and serves the pooled result in T3 Code's "HTTP quota source"
  # format on 127.0.0.1:8747. T3 Code polls it (Settings -> Providers -> Usage
  # providers). the patched t3code (packages/t3code-unfolded) draws each
  # account as big bars on Usage -> Limits and small bars on the thread
  # details card, next to its native providers (codex, claude). Claude is not
  # bridged: t3's own claude probe already reports it. Each source refreshes
  # in the background every 30s and keeps its last good values when an
  # upstream fails, so requests never wait on the network.
  bridge = pkgs.writeShellApplication {
    name = "t3-quota-bridge";
    runtimeInputs = [ pkgs.python3 ];
    text = ''exec python3 ${./t3-quota-bridge.py} "$@"'';
  };
in
{
  #@# modules/t3-quota-bridge.nix: local HTTP bridge (127.0.0.1:8747) serving
  #@#   z.ai Coding Plan (5h/weekly quota) and OpenRouter (key-limit percent)
  #@#   in T3 Code's HTTP quota source JSON format, so T3 Code's Usage -> Limits
  #@#   page and the thread details card show them next to codex/claude.
  #@#   * upstreams: api.z.ai quota/limit (key from
  #@#     ~/.local/share/opencode/opencode.db credential table, read-only) +
  #@#     openrouter.ai auth/key (db credential 'openrouter', ccr config fallback)
  #@#   * claude is NOT bridged - t3's own claude provider probe reports it
  #@#   * wire once: Settings -> Providers -> Usage providers -> Add HTTP source
  #@#     -> http://127.0.0.1:8747/quota (then thread details -> Usage limits)
  #@#   * curl 127.0.0.1:8747/ to see the served JSON by hand
  options.nyx.t3-quota-bridge.enable =
    lib.mkEnableOption "z.ai + OpenRouter quota bridge for T3 Code usage limits";

  config = lib.mkIf cfg.enable {
    environment.systemPackages = [ bridge ];

    systemd.user.services.t3-quota-bridge = {
      description = "z.ai + OpenRouter quota bridge for T3 Code usage limits";
      wantedBy = [ "default.target" ];
      serviceConfig = {
        Type = "simple";
        ExecStart = "${bridge}/bin/t3-quota-bridge";
        Restart = "on-failure";
        RestartSec = 5;
      };
    };
  };
}
