{
  pkgs,
  src,
  name ? "no-inline-nix-files",
  maxLines ? 3,
  excludes ? [ ],
  includeDefaultExcludes ? true,
}:
let
  args = [
    "--max-lines"
    (toString maxLines)
  ]
  ++ pkgs.lib.optionals (!includeDefaultExcludes) [ "--no-default-excludes" ]
  ++ pkgs.lib.concatMap (pattern: [
    "--exclude"
    pattern
  ]) excludes
  ++ [ (toString src) ];
in
pkgs.runCommand name
  {
    nativeBuildInputs = [ pkgs.python3 ];
  }
  ''
    python3 ${./no-inline-nix-files.py} ${pkgs.lib.escapeShellArgs args}
    touch "$out"
  ''
