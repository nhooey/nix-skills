{
  inputs,
  ...
}:
{
  imports = [
    inputs.devshell.flakeModule
    inputs.treefmt-nix.flakeModule
  ];

  perSystem =
    {
      pkgs,
      system,
      ...
    }:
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
        text = builtins.readFile ../scripts/nix-skills;
      };
    in
    {
      # The bats suite under tests/, run against the bundled scripts with
      # stub `nix` on PATH, so it needs no network or store.
      checks.bats =
        pkgs.runCommand "nix-skills-bats"
          {
            src = pkgs.lib.fileset.toSource {
              root = ../.;
              fileset = pkgs.lib.fileset.unions [
                ../scripts
                ../skills
                ../tests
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

      # Builds the tool, which runs shellcheck over scripts/nix-skills.
      checks.nix-skills-tool = nix-skills-tool;

      devshells.default = {
        devshell = {
          name = "nix-skills";
          motd = "Entered the nix-skills dev shell. Run `menu` to list commands.";
        };
        commands = [
          # ci
          {
            category = "ci";
            name = "check";
            command = "nix flake check";
            help = "Run all flake checks (bats, nix-skills-tool, formatting)";
          }

          # dev
          {
            category = "dev";
            name = "fmt";
            command = "nix fmt";
            help = "Format all repository files with treefmt";
          }
          {
            category = "dev";
            package = nix-skills-tool;
            help = "Run the bats suite, scaffold a skill, or update the per-skill flake locks";
          }

          # maintenance
          {
            category = "maintenance";
            name = "update-flake";
            command = "nix flake update";
            help = "Update the root flake.lock";
          }
        ];
      };

      treefmt = {
        projectRootFile = "flake.nix";
        programs = {
          nixfmt.enable = true;
          shfmt = {
            enable = true;
            indent_size = 2;
          };
          yamlfmt.enable = true;
        };
        settings.formatter.markdown-sentence-per-line = {
          command = pkgs.lib.getExe inputs.document-skills.packages.${system}.markdown-sentence-per-line;
          includes = [ "*.md" ];
        };
      };
    };
}
