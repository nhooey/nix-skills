{ pkgs }:
{
  helper = pkgs.writeShellScript "helper" ''
    set -euo pipefail
    first="$1"
    second="$2"
    printf '%s %s\n' "$first" "$second"
  '';

  tool = pkgs.writeShellScriptBin "tool" ''
    set -euo pipefail
    msg="hello"
    target="world"
    printf '%s %s\n' "$msg" "$target"
  '';
}
