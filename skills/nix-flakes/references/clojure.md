# Nix + Clojure / ClojureScript

Packaging Clojure and ClojureScript projects with [`clj-nix`](https://github.com/jlesquembre/clj-nix) on top of the conventions in [SKILL.md](../SKILL.md) and [java.md](java.md).

## Packaging

- Use `clj-nix.lib.mkCljApp` (JVM) or `mkCljsApp` (ClojureScript) with `projectSrc = ./.` instead of a hand-written derivation.
- Write defaults out explicitly (`nativeImage.enable = false`, `customJdk.enable = false`, `buildId`, `buildTarget`) so the flake is self-documenting.
- Override `clojure` with the project's `pinnedJdk` (`clojure.override { jdk = pinnedJdk; }`) so build, tests, REPL, and IDE share one JDK.

## Lockfiles

- Commit `deps-lock.json` (clj-nix's Maven dependency lockfile) alongside `flake.lock`.
- Expose `update-deps` (regenerate `deps-lock.json`) and `update-flake` (`nix flake update`) as devshell commands.

## ClojureScript / shadow-cljs

- Build `node_modules` from `package-lock.json` with `pkgs.importNpmLock.buildNodeModules { npmRoot = ./.; inherit nodejs; }` (`nodejs` is required) and symlink it in `preBuild` for offline builds.
- Comment every overridden `buildCommand` on `mkCljsApp` explaining why the default was insufficient (for example, default `clj-builder cljs-compile` not seeing the `:shadow-cljs` alias dependencies).
- In any devshell command that relinks `node_modules`, remove it only when `readlink -f` starts with `${builtins.storeDir}` so a developer's own `npm install` survives.

## Checks and dev shell

- Wire `cljfmt check`, `clj-kondo`, and the project's test runner (`clojure -M:test`, `bb test`, etc.) into `checks.${system}`; in polyglot repos, drive `cljfmt` through `treefmt-nix`.
- Ship `clj-kondo`, `cljfmt`, `clojure.override { jdk = pinnedJdk; }`, `nodejs`/`npm` (for ClojureScript), `git`, `tree`, and `jq` in the dev shell.
- Wire warm-REPL devshell commands (`repl`, `repl-nrepl`, `repl-eval`, `repl-test`, `clj-skill`, plus `clojure-lsp` and `clj-kondo`) via a shared `flake-parts` module rather than duplicating per-repo nREPL wrapper scripts.
  Import `clojure-repl-nix.flakeModules.default` directly for standalone use, or `nix-dev-modules.flakeModules.clojure-repl` / `nix-dev-modules.flakeModules.default` when already using `nix-dev-modules`, and enable it with `clojureRepl.enable = true;`.
  `clj-skill` is bundled by default with no extra `agent-skills-nixpkgs` flake input needed; pass `cljSkillPackage = null;` only to opt out.

## References

- [`clj-nix`](https://github.com/jlesquembre/clj-nix), [`cljfmt`](https://github.com/weavejester/cljfmt), [`clj-kondo`](https://github.com/clj-kondo/clj-kondo), [shadow-cljs](https://github.com/thheller/shadow-cljs).
