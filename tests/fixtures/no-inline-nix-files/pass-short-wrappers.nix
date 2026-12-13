{ pkgs }:
{
  oneLine = pkgs.writeShellScriptBin "wrap-one" ''
    exec ${pkgs.coreutils}/bin/echo "$@"
  '';

  twoLines = pkgs.writeText "short.txt" ''
    line one
    line two
  '';

  threeLines = pkgs.writeShellApplication {
    name = "wrap-three";
    text = ''
      set -euo pipefail
      export FOO=bar
      exec ${pkgs.coreutils}/bin/env
    '';
  };

  shortAttr.text = ''
    alpha = 1
    beta = 2
    gamma = 3
  '';
}
