{ pkgs }:
pkgs.writeTextFile {
  name = "config.toml";
  text = ''
    [section]
    alpha = 1
    beta = 2
    gamma = 3
  '';
}
