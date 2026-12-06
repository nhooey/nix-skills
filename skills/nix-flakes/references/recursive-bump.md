# Recursive flake-input version bumps

Cascade `nix flake update` pull requests leaves-first across a multi-repo tree of flakes you own.

## Use `nix-flake-bump-cascade` first

Always run `nix-flake-bump-cascade` (or the repository's configured bump dispatcher) for multi-repo or recurring flake-input bumps instead of spawning LLM subagents to hand-run `nix flake update`, `nix flake check`, commits, and pull requests.
If the bump tool hits a bug or limitation, fix the tool instead of working around it with ad-hoc subagent loops.
Use the helper scripts below only for ad-hoc lock inspection or in environments where `nix-flake-bump-cascade` is unavailable.

## Helper scripts

All scripts live in `../scripts/` (each supports `--help`, finds sibling scripts relative to itself, and reads the flake in the current working directory).
They require `gh`, `jq`, `nix`, and `git` on `PATH`; `run-bump-pull-request.sh` also requires Nix ≥2.19, `awk`, and `create-or-update-pull-request.sh` (from `github-pull-requests`, in the consumer checkout's `.agents/skills/` or on `PATH`).

| Script | Purpose | Step |
| --- | --- | --- |
| `scripts/list-filtered-inputs.sh` | Apply a jq predicate to lock nodes; emit TSV `key owner repo rev ref` | 1 |
| `scripts/find-behind-inputs.sh` | Query `gh api .../commits/$ref` per input; emit TSV `key owner repo rev head ref` (`head=UNRESOLVED` on lookup failure) | 2 |
| `scripts/classify-direct-vs-transitive.sh` | Walk `inputs` edges (including `follows` arrays) to list each node's parents (`root` means direct) | 3 |
| `scripts/run-bump-pull-request.sh` | Fetch, branch, `nix flake update`, `nix flake check`, commit, push, open PR via `create-or-update-pull-request.sh` | 5 |
| `scripts/verify-cascade-complete.sh` | Re-run behind-input scan; exit 0 with `all green`, or 1 with remaining mismatches (`UNRESOLVED` counts as behind) | 8 |

## Preflight

1. Inventory lock files with `git ls-files '*flake.lock' '**/flake.lock'` (plus `git ls-files -o --exclude-standard '*flake.lock' '**/flake.lock'`).
   Stop if none exist.
2. Verify `gh auth status` succeeds; stop if unauthenticated.
3. Confirm with the user (or from context):
   - **Filter predicate:** jq expression against each lock node's `.value` (defaults to `.locked.owner == "<gh login>"`).
   - **Branch overrides (optional):** explicit ref per input whose `original.ref` is missing or stale.

Fixed rules: one pull request per consumer flake bundling all its behind inputs; a human merges each pull request before the next hop starts (no `gh pr merge --auto`); the agent drives the scripts directly.

## Workflow

1. **Filter the lock graph:** run `scripts/list-filtered-inputs.sh '<predicate>'`.
2. **Discover behind inputs:** run `scripts/find-behind-inputs.sh '<predicate>'` (set `OWNER=<owner>` only to override every input's owner for forks under one account).
   Show the user what will land for each behind input:

   ```sh
   gh api "repos/$owner/$repo/compare/$rev...$head" \
     --jq '.commits[] | "\(.sha[0:10])  \(.commit.author.date[0:10])  \(.commit.message | split("\n")[0])"'
   ```

3. **Classify direct vs transitive:** run `scripts/classify-direct-vs-transitive.sh '<predicate>'`.
   `root` among a node's parents means direct; an empty list means unreferenced.
4. **Plan leaves-first and get approval:** direct behind inputs take 1 PR; transitive inputs take 1 PR per hop, bundling all behind inputs in the same consumer into one PR.
   Show a plan table (`# | Consumer | Branch | Inputs to bump | Blocked on`) and wait for go/no-go.
5. **Execute per-PR loop:** for each planned PR, run:

   ```sh
   CONSUMER_REPO=<path> BRANCH=<topic> BASE=<default-branch> \
     SUBJECT='Bump <inputs>' BODY='<paragraphs>' \
     scripts/run-bump-pull-request.sh <input1> [<input2> ...]
   ```

   If `$BRANCH` already exists from a prior interrupted run, delete it with `git -C "$CONSUMER_REPO" branch -D "$BRANCH"` and retry.
   Wait for green checks and human merge before starting the next hop (use `github-pull-requests` when available).
6. **Commit and PR text:** follow `git-hygiene-and-workflows` and `github-pull-requests`:
   - **Subject:** `Bump <input1>, <input2>, <input3>` (inputs sorted alphabetically).
   - **Body:** one blank-line-separated paragraph or list item per input (`<input>: <PR number(s)> — <what changed>`).
   - Re-sync the PR title/body after any commit amend.
7. **Verify cascade completion:** after the final PR merges, run `scripts/verify-cascade-complete.sh '<predicate>'`.
   Expect exit 0 (`all green`); surface any remaining lines instead of declaring success.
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
