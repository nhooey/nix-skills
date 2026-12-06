# Nix + JVM / Java

Apply the single-toolchain pinning rule in [SKILL.md](../SKILL.md): define one `pinnedJdk` and thread it through every consumer.

## IDE-friendly JDK symlink

A JDK's Nix store path changes on every nixpkgs update, breaking IDEs (IntelliJ, Cursor, VS Code, Eclipse) that cache the absolute path.
Symlink the resolved JDK into the workspace from a `devshell.startup` hook and point the IDE at that stable path:

```nix
devshell.startup.link-jdk.text = ''
  ln -sfn ${pinnedJdk} "$PRJ_ROOT/nix-jdk"
'';
```

Add `nix-jdk` to `.gitignore`.

## Override the JDK on JVM-based tools

Each JVM tool picks its own default JDK; override it explicitly using the tool-specific argument name:

```nix
clojure.override { jdk = pinnedJdk; }
gradle.override  { java = pinnedJdk; }
maven.override   { jdk_headless = pinnedJdk; }
sbt.override     { jre = pinnedJdk; }
```

- **gradle:** the wrapper forwards unknown arguments to `gradle-unwrapped` and silently ignores them, so `gradle.override { jdk = ... }` builds the default JDK without error; always use `java`.
- **maven:** `maven.override { jdk = ... }` fails evaluation; use `jdk_headless`.

## `lowPrio` for clashing wrappers

When a tool wrapped with `pinnedJdk` clashes on `PATH` with another package exporting the same binary, demote the secondary package instead of removing it:

```nix
packages = [
  (clojure.override { jdk = pinnedJdk; })
  (lib.lowPrio someOtherToolThatExportsClojure)
];
```

## References

- [Nixpkgs manual: Java](https://nixos.org/manual/nixpkgs/stable/#sec-language-java): JDK/JRE packages and JRE overrides.
