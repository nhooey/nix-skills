#!/usr/bin/env bash
# Stub of github-hygiene-pull-request-mirrors-commit's PR body program for
# the bats suite. Outside tests/stubs itself, so it is on PATH only where a
# test puts it. Logs each call to $STUB_LOG, one argument per line after a
# `create-or-update-pull-request.sh` header, then the subject of the commit
# HEAD is on and whether origin has HEAD's branch at that commit, so a test
# can tell the commit and the push came first.
set -euo pipefail

{
  echo create-or-update-pull-request.sh
  printf '  %s\n' "$@"
  echo "  HEAD: $(git log -1 --format=%s)"
  read -r pushed _ < <(git ls-remote origin "refs/heads/$(git branch --show-current)")
  if [[ ${pushed-} == "$(git rev-parse HEAD)" ]]; then
    echo "  pushed: yes"
  else
    echo "  pushed: no"
  fi
} >>"$STUB_LOG"

echo "created ${GH_PR_URL:-https://github.com/example/consumer/pull/1}"
