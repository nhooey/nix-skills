# Reconcile or nudge for project AI skills declared in .agents/skills.yaml.
if command -v agent-skills-catalog-reconcile >/dev/null 2>&1 &&
  [ -f "${XDG_DATA_HOME:-$HOME/.local/share}/agent-skills-catalog/catalog.json" ]; then
  agent-skills-catalog-reconcile --no-fetch --quiet || true
elif [ ! -f .agents/skills/.agent-skills-catalog-state.json ]; then
  printf '%s\n' \
    'hint: project AI skills are declared in .agents/skills.yaml' \
    'hint: run `nix run github:nhooey/agent-skills-nix#reconcile` to sync them' >&2
fi
