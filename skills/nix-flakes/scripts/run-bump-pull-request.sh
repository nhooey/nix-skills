#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
run-bump-pull-request.sh — execute one consumer-flake bump as a PR.

Usage:
  CONSUMER_REPO=<path> BRANCH=<name> BASE=<base-branch> \
  SUBJECT=<subject>    BODY=<body> \
  run-bump-pull-request.sh <input1> [<input2> ...]

Env:
  CONSUMER_REPO  absolute path to the consumer-flake checkout
  BRANCH         topic branch name to create from origin/$BASE
  BASE           consumer's default branch (e.g. master, main); also the
                 PR base, so the PR targets the branch it was cut from.
  SUBJECT        commit subject, and so the PR title
  BODY           commit body, and so the PR body; blank-line separated
                 paragraphs, lists and headings as Markdown.

The PR body program:
  The PR is opened, or an open one re-synced, by
  create-or-update-pull-request.sh from the github-hygiene-pull-request-
  mirrors-commit skill, which renders the title and body from the commit
  with lists kept. It is looked up in the consumer checkout's
  .agents/skills/github-hygiene-pull-request-mirrors-commit/scripts/,
  else on PATH; without either the script stops before touching git.

Preflight:
  • Requires nix ≥2.19 — earlier versions silently ignore positional
    `nix flake update <input>` args and update every input.
  • Fails fast if $BRANCH already exists locally (e.g. from a prior
    half-finished run). Recovery: `git -C "$CONSUMER_REPO" branch -D "$BRANCH"`.

Steps (fail-fast on any non-zero exit):
  1. cd "$CONSUMER_REPO"
  2. git fetch --quiet origin
  3. git checkout -b "$BRANCH" "origin/$BASE"
  4. nix flake update <inputs ...>
  5. nix flake check
  6. git add flake.lock && git commit -m "$SUBJECT" -m "$BODY"
  7. git push -u origin "$BRANCH"
  8. create-or-update-pull-request.sh sync --base "$BASE" --head "$BRANCH" \
       --repo <the consumer's owner/repo>

Prints the PR URL to stdout on success; the program's own report goes to
stderr.

Requires: git, nix (≥2.19), gh, awk, the PR body program.
EOF
}

case "${1-}" in -h | --help)
  usage
  exit 0
  ;;
esac

: "${CONSUMER_REPO:?set CONSUMER_REPO}"
: "${BRANCH:?set BRANCH}"
: "${BASE:?set BASE (the consumer default branch)}"
: "${SUBJECT:?set SUBJECT (commit + PR title)}"
: "${BODY:?set BODY (commit + PR body, blank-line separated paragraphs)}"

if [[ $# -eq 0 ]]; then
  echo "run-bump-pull-request.sh: need at least one input name to bump" >&2
  exit 2
fi

nix_ver=$(nix --version | awk '{print $NF}')
awk_version_check='BEGIN { split(v, a, "."); if ((a[1]+0) < 2 || ((a[1]+0) == 2 && (a[2]+0) < 19)) exit 1; exit 0 }'
if ! awk -v v="$nix_ver" "$awk_version_check"; then
  echo "run-bump-pull-request.sh: nix $nix_ver detected; need ≥2.19 for positional 'nix flake update <input>' args (older nix silently bumps every input). Upgrade nix or run the bump steps inline." >&2
  exit 1
fi

cd "$CONSUMER_REPO"

# The PR body program, where the dev shell installs it, else on PATH.
pr_skill=github-hygiene-pull-request-mirrors-commit
pr_program=.agents/skills/$pr_skill/scripts/create-or-update-pull-request.sh
if [[ -x $pr_program ]]; then
  pr_program=$PWD/$pr_program
elif ! pr_program=$(command -v create-or-update-pull-request.sh); then
  echo "run-bump-pull-request.sh: create-or-update-pull-request.sh not found in $CONSUMER_REPO/.agents/skills/$pr_skill/scripts/ or on PATH. Install the $pr_skill skill." >&2
  exit 1
fi

if git rev-parse --verify --quiet "refs/heads/$BRANCH" >/dev/null; then
  echo "run-bump-pull-request.sh: branch '$BRANCH' already exists in $CONSUMER_REPO. Delete it first (e.g. \`git -C \"$CONSUMER_REPO\" branch -D $BRANCH\`) or pick a different BRANCH." >&2
  exit 1
fi

git fetch --quiet origin
git checkout -b "$BRANCH" "origin/$BASE"

nix flake update "$@"
nix flake check

git add flake.lock
git commit -m "$SUBJECT" -m "$BODY"
git push -u origin "$BRANCH"

repo=$(gh repo view --json nameWithOwner --jq .nameWithOwner)
"$pr_program" sync --base "$BASE" --head "$BRANCH" --repo "$repo" >&2
gh pr view "$BRANCH" --repo "$repo" --json url --jq .url
