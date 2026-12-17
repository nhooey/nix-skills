---
name: nix-flakes
description: Load when writing or debugging Nix flakes, NixOS/nix-darwin/Home Manager modules, closures/string context, *2nix/JVM/Clojure builds, or input bumps.
allowed-tools:
  - 'Bash(gh api *)'
---

# Nix flakes

Opinionated Nix flake conventions, language packaging guidance, and multi-repo input-bump workflows.
All scripts live under `scripts/` inside this skill's directory; run them by absolute path from the target repository's working directory.

## Topic routing

Load the matching reference before acting on a specialised topic:

| Topic | Reference | When to load |
| --- | --- | --- |
| `*2nix` language packaging | [references/language-packaging.md](references/language-packaging.md) | Before writing `packages.<system>` outputs that depend on third-party dependencies |
| JVM and Java | [references/java.md](references/java.md) | Pinning a JDK across JVM tools, IDE-stable `nix-jdk` symlink, clashing wrappers |
| Clojure and ClojureScript | [references/clojure.md](references/clojure.md) | Packaging with `clj-nix`, `deps-lock.json`, shadow-cljs `node_modules` |
| Recursive input bumps | [references/recursive-bump.md](references/recursive-bump.md) | Cascading `nix flake update` pull requests across a multi-repo lock tree |
| Profiling flake checks | [references/check-profiling.md](references/check-profiling.md) | Measuring eval, derivation, and per-test check latency without polluting `$out` |
| Worked Nix examples | [model-tiers/standard.md](model-tiers/standard.md) | Full skeleton, attribute-collapse, toolchain-pin, devshell, string-context, and symlink-workaround snippets |
| Claude Code specifics | [harness/claude-code.md](harness/claude-code.md) | `${CLAUDE_SKILL_DIR}`, `${CLAUDE_PROJECT_DIR}`, `!` preferences injection, `Monitor` |

## On load: create or update

Inventory the current repository's flakes first with `git ls-files -co --exclude-standard 'flake.nix' '**/flake.nix'` (tracked and untracked, excluding gitignored):

- **No flakes: create one without asking.**
  Detect languages with `scripts/detect-project-language.sh` (emits one slug per line such as `rust`, `node-pnpm`, `python-poetry`, `clojure`, `java-gradle`).
  Scaffold a `flake.nix` following the conventions below (pinned deduplicated inputs, `flake-parts.lib.mkFlake` + `nix-systems/default`, `numtide/devshell`, `numtide/treefmt-nix`, single toolchain constant read from `rust-toolchain.toml`/`.nvmrc`/etc. when applicable, sorted devshell commands with categories and `help`, and `result`/`result-*` in `.gitignore`).
  If the detector exits 1, scaffold a minimal `flake-parts` skeleton with `devshell` and `treefmt-nix`.
  Verify evaluation with `nix flake metadata` (or `nix flake show --all-systems --no-write-lock-file`).
  Wait for the user's `*2nix` pick from [references/language-packaging.md](references/language-packaging.md) before adding `packages` outputs that depend on third-party dependencies; the dev shell and formatter can land first.
- **One or more flakes: ask which to update.**
  List every `flake.nix` found, numbered, and ask which to bring into line (all, none, or a subset).
  Audit each chosen flake against this skill and edit or summarise as requested; leave the others alone.
- **New sub-flake requested** (for example, "add a flake to `tools/`"): create it directly without asking about existing flakes.

## Input management

- **Pin revisions in `flake.lock`, never in input URLs.**
  Write `url = "github:owner/repo";` without a rev so `nix flake update <input>` manages the lock.
  Treat URL revs (including on non-flake `*-src` inputs) as drift to remove; each sub-flake carries its own `flake.lock`.
- **Deduplicate nixpkgs** with `inputs.<x>.inputs.nixpkgs.follows = "nixpkgs"` on every secondary input.
- **Order inputs `nixpkgs`, `flake-parts`, `systems`, then alphabetical.**
  Match the same order in `outputs = { self, nixpkgs, flake-parts, ... }@inputs:` (with `self` first when destructured).
  Keep an existing deliberate blank-line-separated grouping; re-sort only incidental order.
- **Prefix `dev/flake.nix` partition inputs** (`dev-nixpkgs`, `dev-flake-parts`, `dev-systems`) so `inputs // config.extraInputs` never silently shadows root `inputs.*`.
- **Choose a channel deliberately** (`nixos-YY.MM` for stability or `nixos-unstable` for recent toolchains) and state why in a comment.
- **Avoid relative `path:./subdir` sub-flake inputs in flakes consumed by other flakes.**
  Relative `path:` inputs fail when locked through an intermediate flake ([NixOS/nix#14762](https://github.com/NixOS/nix/issues/14762)) and under sandboxed builders.
  Inline the sub-flake's inputs into the consuming flake instead, letting each inlined source follow only `nixpkgs` (not a shared library) if version skew would break checks.
  Never self-reference the same repo by remote URL (`github:owner/repo?dir=subdir`); a `?dir=` input into a different repo or plain `import ./subdir` (no inputs) is fine.
- **Resolve symlinked parent directories before any `path:` flakeref or input.**
  Nix refuses `path:` URLs, `path:` inputs, and `builtins.getFlake "path:..."` when any parent directory is a symlink (notably `/tmp` and `/var` on macOS); pass `pwd -P` or `realpath`.
  Run `scripts/check-symlinked-parent-path-flakeref.sh` to re-verify against the installed Nix (exit 0 `still-broken`, 1 `fixed`, 2 inconclusive).
- **Use `nix-flake-bump-cascade` for multi-repo or recurring flake-input bumps.**
  Always run `nix-flake-bump-cascade` (or the repository's configured bump dispatcher) instead of spawning LLM subagents to hand-run `nix flake update`, `nix flake check`, commits, and pull requests.
  If the bump tool hits a bug or limitation, fix the tool instead of working around it with ad-hoc subagent loops; see [references/recursive-bump.md](references/recursive-bump.md).

## Structure and style

- **Use `flake-parts.lib.mkFlake { inherit inputs; }` with `nix-systems/default`** for every flake except a one-shot fixture that will never grow a second output.
- **Bind the whole inputs attrset** via `outputs = { ... }@inputs:` and resolve `pkgs` once.
- **Prefer `inherit` over `with`** (`inherit (pkgs) ...;`); keep `with` only for tight one- or two-attribute scopes like `meta`.
- **Collapse repeated dotted attribute assignments** into a single nested attrset whenever two or more attributes share a prefix; keep dotted form only for a single leaf attribute (such as `inputs.nixpkgs.follows = "nixpkgs";`).
- **Never inline multi-line file contents in Nix.**
  Put scripts, configs, and templates in their own files and read them with `builtins.readFile` or `pkgs.replaceVars ./file { ... }`; one-line commands may stay inline.
- **Drop or complete half-adopted modules.**
  If an input like `flake-parts` is declared in `inputs` but unused in `outputs`, either migrate to it or remove it.
- **Use `stdenv.hostPlatform.is*`, never `stdenv.is*`.**
  Replace all deprecated `stdenv.isDarwin`/`isLinux`/`isAarch64`/etc. checks with `stdenv.hostPlatform.is*` (`stdenv.system` is not deprecated).
  Trace warnings from inputs with `nix eval --option abort-on-warn true --show-trace .#<attr>`.
- **Preserve Nix string context for runtime paths.**
  Coerce path values with `"${path}"` (or `pkgs.writeText` / `builtins.path`), never `toString path`, when embedding them into launchd/systemd units, wrappers, or generated configs, because `toString` strips Nix string context and causes Nix to drop the path from the closure.
  Verify path-typed module options with `builtins.hasContext` in module tests.
- **Use `recursive = true` on Home Manager directories selected by macOS GUI apps or Chromium.**
  `xdg.dataFile.<dir>.source` and `home.file.<dir>.source` default to a single directory symlink into `/nix/store`, which macOS's `NSOpenPanel` and Chromium dereference to an immutable store path that breaks across switches; setting `recursive = true` creates a real directory of per-file symlinks so the selected path stays stable across upgrades.
- **Name Nix repositories `nix-*` vs `*-nix` by role.**
  Lead with `nix-` when the repository is a Nix-native tool, workflow, benchmark, or skill pack about Nix (for example `nix-direnv`, `nix-unit`, `nix-flake-bump-cascade`, `nix-skills`).
  End with `-nix` (or `-nixpkgs` for package aggregators) when the repository packages, builds, or wraps an external non-Nix tool, language ecosystem, or third-party skill set for Nix (for example `treefmt-nix`, `clj-nix`, `swiftpm-nix`, `agent-skills-nix`).
- **Do not bury validation on the right-hand side of a short-circuiting `assert`.**
  Because Nix evaluates `&&` and `||` lazily, an expression like `assert !(a && validate b);` skips validating `b` whenever `a` is `false`; assert input validity unconditionally in its own `assert` before combining predicates.

## Toolchain pinning

Hoist a toolchain to a single constant only when **both** hold:

1. **A version axis exists in nixpkgs** (for example `pkgs.nodejs_22` vs `pkgs.nodejs_20`, `pkgs.jdk21` vs `pkgs.jdk17`, or a `rust-bin` channel; unversioned attributes like `pkgs.bun` or `pkgs.git` do not qualify).
2. **More than one consumer uses it** (build, dev shell, IDE, CI checks).

Otherwise leave it inline.
For clashing binaries on `PATH`, demote one package with `lib.lowPrio`.
For IDEs that cache toolchain store paths, symlink the resolved toolchain into the workspace from a devshell startup hook and gitignore the link.

## Dev shell, formatting, and checks

- **Use `numtide/devshell`** rather than `mkShell`.
- **Keep `devShells.default` free of the repository's own compiled package** (including `pkgs.writeShellApplication` wrappers whose `runtimeInputs` depend on it, or `craneLib.devShell { checks = self.checks.${system}; }`), so `direnv` and `nix develop` stay instant across source edits.
  Put toolchains and script runtime dependencies in `devshells.default.packages`, invoke repository scripts through `command = ''exec "$PRJ_ROOT/tools/..." "$@"''`, and reserve the Nix-built package for `packages.*`, `apps.*`, and `checks.*`.
  Verify that `nix-store --query --requisites "$(nix eval --raw .#devShells.<system>.default.drvPath)"` does not list the repository's own package `.drv`.
- **Every command has a lowercase `category` and a `help` string**, sorted by `(category, name)` with a matching `# <category>` header comment and one blank line between categories.
- **Never shadow shell keywords or builtins** (`test`, `time`, `cd` — use `tests`); verify candidates with `type -a <name>`.
- **Ship every contributor tool in the shell** and expose dependency refreshes as commands (`update-deps`, `update-flake`, `update-lockfile`).
- **Factor repeated shell preambles** into a `pkgs.writeShellApplication` script on `PATH`; one-line devshell commands run under bash, while anything longer belongs in a script file.
- **`motd` greets with the shell name and points at `menu`** without printing the full command list.
- **Guard commands that relink developer state** (such as `./node_modules`): remove only if `readlink -f` starts with `builtins.storeDir` (passed via `runtimeEnv`).
- **Format with `numtide/treefmt-nix`** (sets `formatter.${system}` for `nix fmt`) instead of hand-rolled formatter loops.
- **Wire formatters, linters, and tests into `checks.${system}`** so `nix flake check` is the single CI entry point.
- **Keep check `$out` deterministic — never write timings, timestamps, or `junit.xml` into `$out`.**
  Writing wall-clock data into `$out` breaks reproducibility (`nix build --check`) and content-addressed deduplication, and leaves `$out` unpopulated on test failure; emit per-test timings to stdout (read via `nix log`) or write local JUnit reports to `/tmp`, and see [references/check-profiling.md](references/check-profiling.md) for the three-layer profiling workflow.
- **Enumerate repo files with `git ls-files -z`, not `find`**, matching what Nix flakes see and staying null-safe (use `find` only when deliberately acting on untracked/ignored artifacts, with a comment).

## Preferences

Read `nix-flakes.preferences.md` beside this skill's folder, then `.agents/skills/nix-flakes.preferences.md` in the project, if either exists.
A project's file overrides the user's, and the user's overrides this skill's defaults.

## Related skills

Load these external skills when their workflow applies (if missing from your skill listing, tell the user and ask whether to install them):

- `git-hygiene-and-workflows`: bump commit message format, safe force-pushing of rebased fork branches, and tidying merged bump branches after a cascade.
- `github-pull-requests`: opening and syncing commit-mirrored pull requests (`git-marshal sync`) and watching check runs, comments, and merges during a bump cascade.
