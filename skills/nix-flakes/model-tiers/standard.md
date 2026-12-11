---
tier: standard
min-era: 2024
---

# Worked Nix flake examples

Concrete Nix and shell snippets for the conventions in [SKILL.md](../SKILL.md).

## Minimal `flake-parts` + `devshell` + `treefmt-nix` skeleton

```nix
{
  description = "Example project flake";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable"; # rolling channel for current toolchains
    flake-parts = {
      url = "github:hercules-ci/flake-parts";
      inputs.nixpkgs-lib.follows = "nixpkgs";
    };
    systems.url = "github:nix-systems/default";
    devshell = {
      url = "github:numtide/devshell";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    treefmt-nix = {
      url = "github:numtide/treefmt-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    {
      self,
      nixpkgs,
      flake-parts,
      systems,
      ...
    }@inputs:
    flake-parts.lib.mkFlake { inherit inputs; } {
      systems = import systems;
      imports = [
        inputs.devshell.flakeModule
        inputs.treefmt-nix.flakeModule
      ];

      perSystem =
        { pkgs, ... }:
        {
          devshells.default = {
            name = "myproject";
            motd = ''
              {bold}{14}Entering myproject dev shell{reset}
              Run {bold}menu{reset} to list available commands.
            '';
            commands = [
              # build
              { category = "build"; name = "compile"; help = "Compile the project"; command = "..."; }
              { category = "build"; name = "package"; help = "Build release package"; command = "..."; }

              # ci
              { category = "ci"; name = "check"; help = "Run all flake checks"; command = "nix flake check"; }
              { category = "ci"; name = "fmt-check"; help = "Verify formatting"; command = "nix fmt -- --fail-on-change"; }

              # dev
              { category = "dev"; name = "watch"; help = "Run in watch mode"; command = "..."; }
            ];
          };

          treefmt = {
            projectRootFile = "flake.nix";
            programs = {
              nixfmt.enable = true;
              shfmt.enable = true;
            };
          };
        };
    };
}
```

## `inherit` over `with`

Prefer explicit `inherit`:

```nix
inherit (pkgs) coreutils findutils git;
inherit (pkgs.lib) optional optionals;
```

Over unscoped `with`:

```nix
with pkgs;
with pkgs.lib;
```

## Collapse repeated dotted attribute assignments

Before:

```nix
services.foo.enable = true;
services.foo.scope = "personal";
services.foo.skills = [
  "a"
  "b"
];
```

After:

```nix
services.foo = {
  enable = true;
  scope = "personal";
  skills = [
    "a"
    "b"
  ];
};
```

## Single-source-of-truth toolchain constant

```nix
let
  toolchain = pkgs.someToolchain_42; # the one knob
  build = pkgs.buildSomething.override { inherit toolchain; };
in
{
  packages.default = build;
  devShells.default = pkgs.mkShell {
    nativeBuildInputs = [
      toolchain
      build
    ];
  };
}
```

## Null-safe file enumeration with `git ls-files`

```sh
git ls-files -z '*.nix' | while IFS= read -rd '' f; do nixfmt "$f"; done
git ls-files -co --exclude-standard '*.nix' # tracked + untracked, excluding gitignored
```

## Finding deprecated `stdenv.is*` checks

```sh
git grep -nE 'stdenv\.is[A-Za-z0-9_]+'
nix eval --option abort-on-warn true --show-trace .#default
```

## Preserve string context for runtime paths

Avoid `toString` on path values in service units, wrappers, or generated configs, because it strips Nix string context and drops the referenced store path from the closure:

```nix
# Bad: strips string context, so Nix omits cfg.configFile from the closure
launchd.agents.example.serviceConfig.ProgramArguments = [
  "${pkgs.example}/bin/example"
  "--config"
  (toString cfg.configFile)
];

# Good: string interpolation preserves string context and keeps cfg.configFile in the closure
launchd.agents.example.serviceConfig.ProgramArguments = [
  "${pkgs.example}/bin/example"
  "--config"
  "${cfg.configFile}"
];
```

Verify path-typed module options preserve string context in module tests:

```nix
assert builtins.hasContext (builtins.elemAt eval.config.launchd.agents.example.serviceConfig.ProgramArguments 2);
```

## Symlinked parent directories on `path:` flakerefs

Hand Nix the physical path when evaluating a `path:` flakeref or input inside `/tmp` or `/var` on macOS:

```sh
dir="$(cd "$BATS_FILE_TMPDIR" && pwd -P)/my-flake" # or: realpath
nix build "path:$dir#default"
```

Upstream context:

- Introduced in Nix 2.20 ([NixOS/nix#9497](https://github.com/NixOS/nix/pull/9497)); bare-path flakerefs (`nix build /tmp/x#a`) were fixed in 2.27.0 ([NixOS/nix#12286](https://github.com/NixOS/nix/pull/12286)), while `path:` URLs, `path:` inputs, and `builtins.getFlake` still enforce `PosixSourceAccessor::assertNoSymlinks` (nearest open issue: [NixOS/nix#11567](https://github.com/NixOS/nix/issues/11567)).
- Re-verify against the installed Nix with `scripts/check-symlinked-parent-path-flakeref.sh` (exit 0 `still-broken`, 1 `fixed`, 2 inconclusive).

## Upstream references

- [nix.dev](https://nix.dev/): official tutorials from the Nix team.
- [Zero to Nix](https://zero-to-nix.com/): flakes-first introduction.
- [Practical Nix Flakes (Serokell)](https://serokell.io/blog/practical-nix-flakes): opinionated project layout walkthrough.
- [NixOS & Flakes Book](https://nixos-and-flakes.thiscute.world/): flake patterns and Home Manager.
- [flake.parts](https://flake.parts/): `flake-parts` docs and module index.
- [NixOS Wiki: Flakes](https://wiki.nixos.org/wiki/Flakes): community reference.
- [`nix-systems/default`](https://github.com/nix-systems/default), [`numtide/treefmt-nix`](https://github.com/numtide/treefmt-nix), [`numtide/devshell`](https://github.com/numtide/devshell).
