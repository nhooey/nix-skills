# Profiling flake checks

Measure `nix flake check` latency across three layers with off-the-shelf tools and zero custom wrapper code.

## Deterministic `$out` rule

Never write wall-clock timestamps, durations, or `junit.xml` into a Nix derivation's `$out`.

- Non-deterministic outputs break bit-for-bit reproducibility and `nix build --check`.
- Changing bytes on every run defeats content-addressed deduplication.
- A failing check never populates `$out`, leaving you without diagnostics when you need them most.

Keep check outputs deterministic (for example, `touch "$out"` for test-only derivations) and read per-test timings from `nix log` (or `-L`), or write JUnit reports to `/tmp` during local `nix develop` runs.

## Three-layer profiling workflow

Profile from the outside in so you optimize the dominant bottleneck first.

### Layer 1: Nix evaluation

Capture a collapsed eval profile without the eval cache and render a flamegraph:

```sh
nix eval --no-eval-cache --eval-profiler flamegraph --eval-profile-file /tmp/eval.collapsed .#checks.aarch64-darwin
flamegraph.pl /tmp/eval.collapsed > /tmp/eval.svg
```

Substitute your target system for `aarch64-darwin` and provide `flamegraph.pl` from `pkgs.flamegraph` (for example `nix run nixpkgs#flamegraph -- /tmp/eval.collapsed > /tmp/eval.svg`).

### Layer 2: Derivation and compile overhead

Run `nix-fast-build` with macOS-safe concurrency and memory bounds to record per-attribute eval and build durations:

```sh
nix-fast-build --no-nom --eval-workers 2 --eval-max-memory-size 2048 --result-file /tmp/nfb.json --flake .#checks.aarch64-darwin
```

`--no-nom` avoids `nix-output-monitor` TTY/CPU overhead, and `--eval-workers 2 --eval-max-memory-size 2048` prevents evaluator memory spikes on macOS.

Rank `.results` by `duration` while distinguishing `EVAL`, `BUILD`, and `cacheStatus`:

```sh
jq -r '.results | sort_by(-(.duration // 0))[] | [(.duration // 0), .type, (.cacheStatus // "-"), .attr] | @tsv' /tmp/nfb.json
```

### Layer 3: Individual test cases

Enable each runner's native per-test stdout timing inside the check derivation and inspect it with `nix log .#checks.<system>.<name>`:

| Ecosystem | Runner flag / config | Notes |
| --- | --- | --- |
| Rust | `cargo-nextest` | Prints per-test durations by default |
| Bash / Bats | `bats --timing` | For parallel runs (`bats --jobs N`), use GNU `pkgs.parallel`, not `pkgs.moreutils` (whose incompatible `parallel` binary breaks `bats --jobs`) |
| Python | `pytest -q --durations=10` | Prints the 10 slowest setup/call/teardown phases |
| Clojure | Kaocha `:kaocha.plugin/profiling` | Reports slowest tests, suites, and namespaces |
| JS / TS | `vitest` / `node --test` | Both emit per-test durations on stdout |
| Swift | `swift test` | Prints per-case elapsed seconds by default |

#### Optional local JUnit XML aggregation

When you want cross-suite ranking across multiple test runs locally, write JUnit XML files to `/tmp` inside `nix develop` (never into `$out`) and merge/sort them with `nixpkgs#python3Packages.junitparser`:

```sh
nix shell nixpkgs#python3Packages.junitparser -c python3 -c '
import glob
from junitparser import JUnitXml

cases = []
for path in glob.glob("/tmp/junit-*.xml"):
    xml = JUnitXml.fromfile(path)
    for suite in xml:
        for case in suite:
            cases.append((case.time or 0.0, f"{case.classname}::{case.name}"))

for elapsed, name in sorted(cases, reverse=True)[:20]:
    print(f"{elapsed:7.3f}s  {name}")
'
```
