# Nix language packaging: choosing a `*2nix` strategy

A `*2nix` library turns a project's language-native lockfile (`Cargo.lock`, `package-lock.json`, `pdm.lock`, `Gemfile.lock`, `composer.lock`, ...) into Nix derivations.
The choice is per project and per language, deciding lockfile shape, regeneration workflow, IFD usage, and CI cache granularity.

## Ask before writing package outputs

Before writing any `packages.<system>` output that depends on third-party dependencies, present the candidates from the table below and let the user pick.
Skip the question only when the project already commits to a tool (for example `gemset.nix` implies `bundix`, `nuget-deps.nix` implies `buildDotnetModule`).
The dev shell and formatter can land before the answer.

## Recommendations per ecosystem

| Ecosystem | Recommendation | Why it's the default | Notable alternatives |
| --- | --- | --- | --- |
| Node: npm | `pkgs.buildNpmPackage` (nixpkgs) | Lockfile-driven, no extra input, maintained in nixpkgs; needs only `npmDepsHash`. | `dream2nix`; `node2nix` (commits generated `.nix`); `npmlock2nix` (abandoned) |
| Node: pnpm | `pkgs.fetchPnpmDeps` + `pkgs.pnpmConfigHook` (nixpkgs) | First-party, models pnpm's content-addressed store; `pnpm.fetchDeps` is deprecated. | `pnpm2nix-nzbr` (separate flake; more flexible for unusual workspaces) |
| Node: yarn v1 | `pkgs.yarnConfigHook` + `yarnBuildHook` (nixpkgs) | Hook-based, lockfile-driven, same shape as the npm builder. | — (`mkYarnPackage` is removed) |
| Node: yarn Berry (v2+) | Per project | No widely accepted `*2nix`; `yarn install --immutable` in a fixed-output derivation is the usual workaround. | For a Berry monorepo, consider switching to pnpm. |
| Python: Poetry | `poetry2nix` (`nix-community`) | Mature, extensive overrides, works from `pyproject.toml` and `poetry.lock`. | `pyproject-nix` when moving to a PEP 621 layout |
| Python: uv, pip-tools, PDM, generic PEP 621 | `pyproject-nix` + `uv2nix` where applicable | Modular; `uv2nix` reads `uv.lock` directly. | `dream2nix` Python module (in flux); `mach-nix` is dead |
| Python: manual or vendored | `pkgs.python3Packages.buildPythonPackage` | Stable, no extra input, fine for small projects with few dependencies. | — |
| Rust: flake-native | `crane` (`ipetkov/crane`) | Per-crate caching, composes well in flakes, widely used in production. | `naersk` (less active); `crate2nix` (per-crate Nix files, more friction) |
| Rust: simple binaries | `pkgs.rustPlatform.buildRustPackage` (nixpkgs) | Reads `Cargo.lock`, no extra input, right for one-binary repos. | `crane` once the project grows past one binary or wants finer caching |
| Go | `pkgs.buildGoModule` (nixpkgs) | Reads `go.mod` and `go.sum`, hashes vendor directory, well maintained. | `gomod2nix` for a committed lockfile at the cost of a regeneration step |
| Haskell: production | `haskell.nix` (IOG) | Powerful and fast; generates Stackage or Cabal Nix itself. | Steep learning curve; reach for it only when `haskellPackages` runs out |
| Haskell: small or library | `haskellPackages.callCabal2nix` (nixpkgs) | First-party and simple, built on `cabal2nix`. | `stack2nix` (less maintained; avoid for new projects) |
| Ruby | `bundix` + `pkgs.bundlerEnv` | `bundix` generates `gemset.nix` from `Gemfile.lock`; `bundlerEnv` builds it. | — |
| Java/Kotlin: Maven | `pkgs.maven.buildMavenPackage` (nixpkgs) | Lockfile-driven through `mvnHash`, first-party, no extra input. | `mvn2nix` (older flake approach; avoid for new projects) |
| Java/Kotlin: Gradle | `gradle2nix` (`tadfisher/gradle2nix`) | Widely used option that copes with Gradle's resolver; generates a Nix-side dependency lock. | Expect friction between Gradle and Nix; see [java.md](java.md) for JDK pinning |
| Scala: sbt | `sbt-derivation` (`zaninime/sbt-derivation`) | `mkSbtDerivation` gives lockfile-style dependency resolution. | Check recent commits against your sbt version |
| Clojure | `clj-nix` (`jlesquembre/clj-nix`) | Active, flake-native, `mkCljApp` and `mkCljsApp`, good shadow-cljs support; see [clojure.md](clojure.md). | — |
| Elixir: mix | `mix2nix` (nixpkgs) | Generates per-dependency Nix from `mix.lock`; first-party. | `dream2nix` Erlang/Elixir module (less mature) |
| OCaml: opam | `opam-nix` (Tweag) | Actively maintained, works with existing opam workflows. | `opam2nix` (older, less maintained; verify before use) |
| PHP: Composer | `pkgs.php.buildComposerProject2` (nixpkgs) | Lockfile-driven, first-party; documented in the nixpkgs manual. | `composer2nix` (older external tool, more friction) |
| C# / .NET | `pkgs.buildDotnetModule` (nixpkgs) | Generates a `nuget-deps.nix` companion; first-party. | — |
| R: reproducible environment | `rix` (`b-rodrigues/rix`) | Built for reproducible analysis stacks. | `rPackages` (nixpkgs) for one-off packages |
| Crystal | `pkgs.crystal.buildCrystalPackage` (nixpkgs) | First-party, reads `shard.lock`. | — |
| Generic or multi-language monorepo | `dream2nix` (`nix-community/dream2nix`) | Aims to unify `*2nix` across ecosystems; maturity varies by language. | Per-ecosystem tools above unless one tool across languages pays for itself |

Verify a third-party candidate before committing to it: check recent commits (within ~6 months), issue tracker responsiveness, [search.nixos.org](https://search.nixos.org/), and the nixpkgs manual.

## Decision shortcuts

- **First-party builder in nixpkgs meets your needs:** use it; no extra input and tracks nixpkgs' release cadence.
- **Granular caching, cross-cutting outputs, or hermetic CI builds:** reach for `crane`, `haskell.nix`, `clj-nix`, or similar specialised tools.
- **Project already uses a tool:** keep it unless the user put it up for review.
- **Language has no good story** (Swift, non-CRAN R packages, niche DSLs): say so and propose a fixed-output derivation that vendors dependencies, or `dream2nix`; do not invent a recommendation.
