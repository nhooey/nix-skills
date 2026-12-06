# Claude Code harness notes

Claude Code-specific environment variables, frontmatter, and tool hooks for `nix-flakes`.

## Skill and project paths

Claude Code expands `${CLAUDE_SKILL_DIR}` to this skill's installed directory and `${CLAUDE_PROJECT_DIR}` to the active project root.
Invoke bundled scripts as:

```sh
"${CLAUDE_SKILL_DIR}/scripts/<script>.sh"
```

## Dynamic preferences injection

In Claude Code sessions, load user and project preferences with:

```sh
cat "${CLAUDE_SKILL_DIR}/../nix-flakes.preferences.md" \
    "${CLAUDE_PROJECT_DIR}/.agents/skills/nix-flakes.preferences.md" 2>/dev/null || true
```

A project's file overrides the user's, and the user's overrides this skill's defaults.

## Permissions and PR monitoring

- `SKILL.md` declares `allowed-tools: ['Bash(gh api *)']` so read-only GitHub API queries during recursive input bumps run without prompting.
- During a multi-repo bump cascade (`references/recursive-bump.md`), arm the `Monitor` loop from `github-pull-requests` to track check runs, review comments, and merges between hops.
