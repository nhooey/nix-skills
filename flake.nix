{
  description = "nix-skills: Claude Code skills marketplace as a Nix flake";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    systems.url = "github:nix-systems/default";
    flake-parts = {
      url = "github:hercules-ci/flake-parts";
      inputs.nixpkgs-lib.follows = "nixpkgs";
    };
    treefmt-nix = {
      url = "github:numtide/treefmt-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    # `agent-skills-nix` is the builder library, not a skill — it turns skill
    # directories into installable flakes and aggregates them.
    agent-skills-nix = {
      url = "github:nhooey/agent-skills-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    document-skills = {
      url = "github:nhooey/document-skills";
      inputs = {
        nixpkgs.follows = "nixpkgs";
        treefmt-nix.follows = "treefmt-nix";
        agent-skills-nix.follows = "agent-skills-nix";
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
        # Bundles numtide/devshell + the motd, install-skills startup, and the
        # standard (ci/dev/maintenance) + skills command lists. The runtime
        # `skills-devshell/` sub-flake is reconciled by the module's startup.
        inputs.agent-skills-nix.flakeModules.devshellSkills
        inputs.treefmt-nix.flakeModule
      ];

      # The module defaults already target `skills-devshell/` at project scope
      # with reconcile/purge, so only the devShell name differs from stock.
      agent-skills-nix.devshellSkills.name = "nix-skills";

      # Expose the declarative reconcile one-liner (system -> shell snippet at
      # --scope=project) so downstream consumers can install this pack with
      # the same idiom the aggregate flakes use, instead of reaching into
      # apps.reconcile.program and appending the scope flag.
      flake.reconcileScript = base.reconcileScript;

      # Reusable flake check helper that rejects multi-line inline files in
      # Nix expressions.
      flake.lib.mkNoInlineNixFilesCheck = import ./lib/mk-no-inline-nix-files-check.nix;

      perSystem =
        { pkgs, system, ... }:
        let
          batsWithLibraries = pkgs.bats.withLibraries (p: [
            p.bats-support
            p.bats-assert
          ]);

          # The repository's own commands (test, new-skill,
          # update-skill-locks), one tool on the dev shell's PATH.
          nix-skills-tool = pkgs.writeShellApplication {
            name = "nix-skills";
            runtimeInputs = [
              batsWithLibraries
              pkgs.gawk
              pkgs.git
              pkgs.jq
              pkgs.parallel
              pkgs.yq-go
            ];
            text = builtins.readFile ./bin/nix-skills;
          };
        in
        {
          packages = base.packages.${system};

          # The bats suite under tests/, run against the bundled scripts with
          # stub `nix` and `gh` on PATH, so it needs no network or store.
          checks.bats =
            pkgs.runCommand "nix-skills-bats"
              {
                src = pkgs.lib.fileset.toSource {
                  root = ./.;
                  fileset = pkgs.lib.fileset.unions [
                    ./bin
                    ./skills
                    ./tests
                  ];
                };
                nativeBuildInputs = [
                  batsWithLibraries
                  pkgs.gawk
                  pkgs.git
                  pkgs.jq
                  pkgs.parallel
                  pkgs.yq-go
                ];
              }
              ''
                cp -r "$src" source
                chmod -R u+w source
                patchShebangs source
                bats --print-output-on-failure --timing --jobs "''${NIX_BUILD_CORES:-4}" source/tests
                touch "$out"
              '';

          # Builds the tool, which runs shellcheck over bin/nix-skills.
          checks.nix-skills-tool = nix-skills-tool;

          # Rejects multi-line inline files in Nix expressions across this repo.
          checks.no-inline-nix-files = import ./lib/mk-no-inline-nix-files-check.nix {
            inherit pkgs;
            src = ./.;
          };

          # Unit tests for lib/no-inline-nix-files.py against standalone fixtures.
          checks.no-inline-nix-files-tests =
            pkgs.runCommand "nix-skills-no-inline-nix-files-tests"
              {
                src = pkgs.lib.fileset.toSource {
                  root = ./.;
                  fileset = pkgs.lib.fileset.unions [
                    ./lib
                    ./tests/fixtures/no-inline-nix-files
                    ./tests/test_no_inline_nix_files.py
                  ];
                };
                nativeBuildInputs = [ pkgs.python3 ];
              }
              ''
                python3 -m unittest discover -s "$src/tests" -p "test_*.py" -v
                touch "$out"
              '';

          apps = base.apps.${system};

          # The devShell's motd, install-skills startup and standard + skills
          # commands come from the imported devshellSkills module; this list
          # concatenates onto its menu.
          devshells.default.commands = [
            {
              category = "dev";
              package = nix-skills-tool;
              help = "Run the bats suite, scaffold a skill, or update the per-skill flake locks";
            }
          ];

          treefmt = {
            projectRootFile = "flake.nix";
            programs = {
              nixfmt.enable = true;
              shfmt.enable = true;
              yamlfmt.enable = true;
            };
            settings.formatter.markdown-sentence-per-line = {
              command = pkgs.lib.getExe inputs.document-skills.packages.${system}.markdown-sentence-per-line;
              includes = [ "*.md" ];
            };
          };
        };
    };
}
