# Recursive flake-input version bumps

Cascade `nix flake update` pull requests leaves-first across a multi-repo tree of flakes you own.

## Use `nix-flake-bump-cascade` first

Always run `nix-flake-bump-cascade` (or the repository's configured bump dispatcher) for multi-repo or recurring flake-input bumps instead of spawning LLM subagents to hand-run `nix flake update`, `nix flake check`, commits, and pull requests.
If the bump tool hits a bug or limitation, fix the tool instead of working around it with ad-hoc subagent loops.
Use the direct `nix flake metadata --json` commands below only for ad-hoc lock inspection or in environments where `nix-flake-bump-cascade` is unavailable.

## Preflight

1. Inventory lock files with `git ls-files -co --exclude-standard '*flake.lock' '**/flake.lock'`.
   Stop if none exist.
2. Verify `gh auth status` succeeds; stop if unauthenticated.
3. Confirm with the user (or from context):
   - **Filter predicate:** jq expression against each lock node's `.value` (defaults to `.locked.owner == "<gh login>"`).
   - **Branch overrides (optional):** explicit ref per input whose `original.ref` is missing or stale.

Fixed rules: one pull request per consumer flake bundling all its behind inputs; a human merges each pull request before the next hop starts (no `gh pr merge --auto`).

## Ad-hoc lock inspection and manual workflow

1. **Filter the lock graph:** query `nix flake metadata --json` with `jq`:

   ```sh
   nix flake metadata --json | jq -r '
     .locks.nodes | to_entries[]
     | select(.key != "root" and (.value.locked.type? == "github"))
     | select(<predicate>)
     | [.key, .value.locked.owner, .value.locked.repo, .value.locked.rev, (.value.original.ref // "HEAD")]
     | @tsv'
   ```

2. **Discover behind inputs:** for each filtered row, compare `.locked.rev` against `gh api "repos/$owner/$repo/commits/$ref" --jq .sha` (override `$owner` only for forks under one account).
   Show the user what will land for each behind input:

   ```sh
   gh api "repos/$owner/$repo/compare/$rev...$head" \
     --jq '.commits[] | "\(.sha[0:10])  \(.commit.author.date[0:10])  \(.commit.message | split("\n")[0])"'
   ```

3. **Classify direct vs transitive:** inspect `.locks.nodes | to_entries[]` edges (`.value.inputs`, following array `follows` paths) in `nix flake metadata --json`.
   `root` among a node's parents means direct; an empty parent list means unreferenced.
4. **Plan leaves-first and get approval:** direct behind inputs take 1 PR; transitive inputs take 1 PR per hop, bundling all behind inputs in the same consumer into one PR.
   Show a plan table (`# | Consumer | Branch | Inputs to bump | Blocked on`) and wait for go/no-go.
5. **Execute per-PR loop:** prefer `nix-flake-bump-cascade` (or the repository's configured bump dispatcher).
   When running a single consumer bump manually, require Nix ≥2.19 (so positional `nix flake update <input>` updates only the named inputs), create a fresh branch off the default branch, run `nix flake update <input1> [<input2> ...]`, run `nix flake check`, commit, push, and open or update the PR with `git-marshal sync`.
   Wait for green checks and human merge before starting the next hop (use `github-pull-requests` when available).
6. **Commit and PR text:** follow `git-hygiene-and-workflows` and `github-pull-requests`:
   - **Subject:** `Bump <input1>, <input2>, <input3>` (inputs sorted alphabetically).
   - **Body:** one blank-line-separated paragraph or list item per input (`<input>: <PR number(s)> — <what changed>`).
   - Re-sync the PR title and body with `git-marshal sync` after any commit amend.
7. **Verify cascade completion:** after the final PR merges, re-run the behind-input scan via `nix-flake-bump-cascade` or `nix flake metadata --json` + `gh api` and surface any remaining mismatches before declaring success.
   Clean up merged bump branches with `git-hygiene-and-workflows`.

## Edge cases

| Case | Handling |
| --- | --- |
| Non-default branch (such as a fork branch) | Read `original.ref` from the lock as the GitHub API ref, not `HEAD`. |
| Rebased and force-pushed fork branch | Lock the new tip; if locked rev is unreachable from `origin/<ref>`, skip upstream PR lookup (use `git-hygiene-and-workflows` for the rebase). |
| Input behind, consumer lock already at tip | Treat consumer as current and bump only this repo. |
| Filter matches nothing | Report and stop; never open an empty PR. |
| `narHash` mismatch after `nix flake update` | Show the mismatch and wait for user direction. |

## Filter recipe library

| Goal | jq predicate against each node's `.value` |
| --- | --- |
| All your repos | `.locked.owner == "<your-login>"` |
| One org | `.locked.owner == "<org>"` |
| Repos by name pattern | `.locked.repo \| startswith("internal-")` |
| Repos on one branch | `.original.ref == "release-2026"` |
| Forks pinned to non-default branches | `.original.ref != null` |
| Everything except a denylist | `.locked.owner == "<you>" and (.locked.repo \| IN("frozen", "archived") \| not)` |
