{ pkgs }:
let
  tomlFormat = pkgs.formats.toml { };
  jsonFormat = pkgs.formats.json { };
in
{
  tomlConfig = tomlFormat.generate "config.toml" {
    core = {
      mode = "strict";
      retries = 3;
    };
  };

  jsonConfig = jsonFormat.generate "settings.json" {
    enabled = true;
    level = "info";
  };
}
