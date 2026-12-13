{
  home.file.".config/demo/config.ini".text = ''
    [core]
    mode = strict
    retries = 3
    timeout = 30
  '';

  xdg.configFile."demo/init.lua" = {
    text = ''
      local M = {}
      M.enabled = true
      M.level = "info"
      return M
    '';
  };
}
