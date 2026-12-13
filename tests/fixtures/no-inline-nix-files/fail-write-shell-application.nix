{ pkgs }:
pkgs.writeShellApplication {
  name = "demo-app";
  runtimeInputs = [ pkgs.jq ];
  text = ''
    set -euo pipefail
    input="$1"
    jq -r '.name' "$input"
    printf 'done\n'
  '';
}
