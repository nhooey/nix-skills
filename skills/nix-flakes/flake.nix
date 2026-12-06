{
  description = "nix-flakes: Agent skill for Nix flake conventions, *2nix language packaging, JVM/Clojure patterns, and recursive input version bumps";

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
      skillName = "nix-flakes";
      src = ./.;
      extraDirs = [
        "harness"
        "model-tiers"
      ];
    };
}
