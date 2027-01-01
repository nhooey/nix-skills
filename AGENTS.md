# nix-skills

Agent skills about Nix (`nix-flakes`, routing `*2nix` language packaging, JVM/Clojure patterns, and recursive input-bump workflows under `references/`), one directory each under `skills/`, published as a Nix flake and a Claude Code plugin marketplace (`.claude-plugin/marketplace.json`).
Each skill directory is also a flake of its own.

## Build and test

- `nix develop`: the dev shell; project AI skills are declared in `.agents/skills.yaml` (reconcile with `nix run github:nhooey/agent-skills-nix#reconcile`).
- `nix flake check`: evaluates every skill package, runs the bats suite under `tests/` and fails on any file `nix fmt` would change.
- `nix-skills test`: runs the bats suite directly, quicker than `nix flake check` while iterating; extra arguments go to bats.
- `nix-skills new-skill NAME DESCRIPTION`: scaffolds `skills/NAME/` (`SKILL.md`, `flake.nix`) and its README row.
- `nix-skills update-skill-locks [NAME...]`: updates the per-skill flakes' locks; `update-flake` covers the top-level lock.
- `tests/`: one `.bats` file per skill's scripts, `nix-skills-tool.bats` for `scripts/nix-skills`, plus `skills.bats` for repository-wide rules. Stub `nix` in `tests/stubs/` stands in for the real one, so the suite runs offline in the build sandbox.
- `nix fmt`: formats every file.
- Offline `no-inline-files` Nix linting: `github:nhooey/nix-dev-modules` `flakeModules.ast-grep-checks` (`nix-no-inline-files.yml`).
