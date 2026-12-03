{
  description = "nix-flake-recursive-bump-input-versions: Claude Code skill for cascading lock-bump PRs across a multi-repo Nix flake tree";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    agent-skills-nix = {
      url = "github:nhooey/agent-skills-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    { nixpkgs, agent-skills-nix, ... }@inputs:
    agent-skills-nix.lib.mkSkillFlake {
      inherit nixpkgs;
      source = import ../../source.nix;
      skillName = "nix-flake-recursive-bump-input-versions";
      src = ./.;
    };
}
