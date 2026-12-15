{
  description = "nix-skills: Claude Code skills marketplace as a Nix flake";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-parts = {
      url = "github:hercules-ci/flake-parts";
      inputs.nixpkgs-lib.follows = "nixpkgs";
    };
    systems.url = "github:nix-systems/default";
    # `agent-skills-nix` is the builder library, not a skill — it turns skill
    # directories into installable flakes and aggregates them.
    agent-skills-nix = {
      url = "github:nhooey/agent-skills-nix";
      inputs = {
        nixpkgs.follows = "nixpkgs";
        flake-parts.follows = "flake-parts";
        systems.follows = "systems";
      };
    };
  };

  outputs =
    {
      nixpkgs,
      flake-parts,
      agent-skills-nix,
      ...
    }@inputs:
    let
      # The skills this repo outputs: every skill under ./skills built into
      # per-skill packages plus the base install/preview apps.  The `name`
      # argument names the aggregate "all" bundle by owner + topic rather than
      # letting it default to the owner-wide `agent-skills-nhooey-all`.  That
      # owner-all is unresolvable — no single repo holds all of nhooey's skills
      # — and collides across every nhooey repo under agent-skills-nixpkgs / nur-packages'
      # last-write-wins `//` merge; the owner+topic name survives, mirroring
      # git-skills's `agent-skills-nhooey-git-all`.  The aggregate carries the
      # home-manager `isFlakeSkillsEnv` passthru itself, so `default` is
      # directly installable.
      base = agent-skills-nix.lib.mkAllSkillsFlake {
        inherit nixpkgs;
        source = import ./source.nix;
        skillsDir = ./skills;
        name = "agent-skills-nhooey-nix-all";
        extraDirs = [
          "harness"
          "model-tiers"
        ];
      };

    in
    flake-parts.lib.mkFlake { inherit inputs; } {
      systems = import inputs.systems;
      imports = [
        inputs.flake-parts.flakeModules.partitions
      ];

      partitionedAttrs = {
        checks = "dev";
        devShells = "dev";
        formatter = "dev";
      };

      partitions.dev = {
        extraInputsFlake = ./dev;
        module = {
          imports = [ ./dev/flake-module.nix ];
        };
      };

      # Expose the declarative reconcile one-liner (system -> shell snippet at
      # --scope=project) so downstream consumers can install this pack with
      # the same idiom the aggregate flakes use, instead of reaching into
      # apps.reconcile.program and appending the scope flag.
      flake.reconcileScript = base.reconcileScript;

      # Reusable flake check helper that rejects multi-line inline files in
      # Nix expressions.
      flake.lib.mkNoInlineNixFilesCheck = import ./nix/lib/mk-no-inline-nix-files-check.nix;

      perSystem =
        { system, ... }:
        {
          packages = base.packages.${system};
          apps = base.apps.${system};
        };
    };
}
