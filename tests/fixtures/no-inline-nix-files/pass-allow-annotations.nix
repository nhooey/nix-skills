{ pkgs }:
{
  # no-inline-nix-files: allow (template with Nix interpolations)
  annotatedAbove = pkgs.writeText "template.conf" ''
    alpha = 1
    beta = 2
    gamma = 3
    delta = 4
  '';

  annotatedInline =
    pkgs.writeShellScriptBin "inline-ok" # no-inline-nix-files: allow
      ''
        set -euo pipefail
        a=1
        b=2
        echo "$a $b"
      '';

  # no-inline-nix-files: allow
  annotatedBlock = pkgs.writeShellApplication {
    name = "block-ok";
    text = ''
      set -euo pipefail
      first=1
      second=2
      echo "$first $second"
    '';
  };

  annotatedTextAttr = pkgs.writeTextFile {
    name = "text-ok.ini";
    # no-inline-nix-files: allow
    text = ''
      [section]
      one = 1
      two = 2
      three = 3
    '';
  };

  # no-inline-nix-files: allow
  home.file.".config/demo/ok.ini".text = ''
    [core]
    one = 1
    two = 2
    three = 3
  '';

  # no-inline-nix-files: allow
  xdg.configFile."demo/ok.lua" = {
    text = ''
      local M = {}
      M.one = 1
      M.two = 2
      return M
    '';
  };
}
