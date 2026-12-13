{ pkgs }:
{
  text = pkgs.writeText "config.json" (builtins.readFile ./config.json);
  script = pkgs.writeShellScriptBin "tool" (builtins.readFile ./tool.sh);
  app = pkgs.writeShellApplication {
    name = "demo-app";
    runtimeInputs = [ pkgs.jq ];
    text = builtins.readFile ./demo-app.sh;
  };
  fileAttr.text = builtins.readFile ./config.ini;
}
