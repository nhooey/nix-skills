{
  description = "nix-skills dev-shell skill set — an isolated sub-flake invoked at RUNTIME by the root devShell, never a root input. The skill sources live only in THIS flake's lock, so the root nix-skills stays a leaf with zero skill inputs and transitive consumers never drag the skill mesh in.";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    systems.url = "github:nix-systems/default";

    # `agent-skills-nix` is the builder library, not a skill — it provides
    # `mkDevshellSkillsFlake`.
    agent-skills-nix = {
      url = "github:nhooey/agent-skills-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # agent-skills-nixpkgs' per-family combinations, surfaced through their own subdir
    # flake. nix-skills is a skill collection, so it takes the
    # `skill-collections` combination.
    agent-skills-nixpkgs-combinations = {
      url = "github:nhooey/agent-skills-nixpkgs?dir=sources/combinations";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    {
      nixpkgs,
      agent-skills-nix,
      agent-skills-nixpkgs-combinations,
      ...
    }@inputs:
    agent-skills-nix.lib.mkDevshellSkillsFlake {
      inherit nixpkgs;
      systems = import inputs.systems;
      name = "nix-skills-devshell";
      envName = "agent-skills-nix-skills-devshell";
      sources = [
        # The skill-collections family's combination, the shell's one source:
        # the shared base plus skill authoring. Nix-skills uses no language or
        # tool the rest of the family doesn't, so it adds nothing.
        { source = agent-skills-nixpkgs-combinations.combinations.skill-collections; }
      ];
    };
}
