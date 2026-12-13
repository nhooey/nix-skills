#!/usr/bin/env python3
"""Check Nix files for multi-line inline files embedded in Nix expressions.

Flags multi-line string literals (> --max-lines logical lines, default 3) in:
- writeText
- writeTextFile
- writeShellScript* (writeShellScript, writeShellScriptBin, ...)
- writeShellApplication
- *.text = ''...'' / text = ''...'' file attributes

Allows:
- builtins.readFile ./<file>
- .source = ./<file>
- pkgs.formats.*.generate
- short 1-3 line wrappers (configurable via --max-lines)
- tests/** (excluded by default during directory traversal)
- lines or blocks annotated with `# no-inline-nix-files: allow`
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from fnmatch import fnmatch
from functools import reduce
from pathlib import Path
import re
import sys
from typing import NamedTuple, TypeVar

S = TypeVar("S")
T = TypeVar("T")

DEFAULT_MAX_LINES = 3
DEFAULT_EXCLUDES: tuple[str, ...] = ("tests/**",)
INTERNAL_SKIP_DIRS: frozenset[str] = frozenset({".git"})

ALLOW_COMMENT_RE = re.compile(r"#\s*no-inline-nix-files:\s*allow\b")
POSITIONAL_BUILDER_RE = re.compile(r"^(?:writeText|writeShellScript[A-Za-z0-9_-]*)$")
ATTRSET_BUILDER_RE = re.compile(r"^(?:writeTextFile|writeShellApplication)$")
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_'-]*")


class Token(NamedTuple):
    kind: str
    value: str
    line: int
    end_line: int


class Violation(NamedTuple):
    path: str
    line: int
    construct: str
    line_count: int
    max_lines: int

    def format(self) -> str:
        return (
            f"{self.path}:{self.line}: inline file in `{self.construct}` "
            f"has {self.line_count} lines (max {self.max_lines}); "
            "extract to a standalone file with builtins.readFile or .source, "
            "or annotate with `# no-inline-nix-files: allow`"
        )


def _unfold(
    step: Callable[[S], tuple[T, S] | None],
    seed: S,
) -> tuple[T, ...]:
    """Iteratively unfold a pure step function into an immutable tuple."""
    items: list[T] = []
    state = seed
    while (res := step(state)) is not None:
        item, state = res
        items.append(item)
    return tuple(items)


def _scan_interpolation(source: str, pos: int, line: int) -> tuple[int, int]:
    """Scan past a `${ ... }` interpolation starting right after `${`."""

    def _step(state: tuple[int, int, int]) -> tuple[tuple[int, int], tuple[int, int, int]] | None:
        idx, cur_line, depth = state
        if depth <= 0 or idx >= len(source):
            return None
        ch = source[idx]
        if ch == "\n":
            return ((idx + 1, cur_line + 1), (idx + 1, cur_line + 1, depth))
        if ch == "{":
            return ((idx + 1, cur_line), (idx + 1, cur_line, depth + 1))
        if ch == "}":
            return ((idx + 1, cur_line), (idx + 1, cur_line, depth - 1))
        if ch == '"':
            end_idx, end_line = _scan_quoted_string(source, idx + 1, cur_line)
            return ((end_idx, end_line), (end_idx, end_line, depth))
        if source.startswith("''", idx):
            end_idx, end_line = _scan_indented_string(source, idx + 2, cur_line)
            return ((end_idx, end_line), (end_idx, end_line, depth))
        if ch == "#":
            nl = source.find("\n", idx)
            end_idx = len(source) if nl == -1 else nl + 1
            end_line = cur_line if nl == -1 else cur_line + 1
            return ((end_idx, end_line), (end_idx, end_line, depth))
        if source.startswith("/*", idx):
            close = source.find("*/", idx + 2)
            end_idx = len(source) if close == -1 else close + 2
            end_line = cur_line + source.count("\n", idx, end_idx)
            return ((end_idx, end_line), (end_idx, end_line, depth))
        return ((idx + 1, cur_line), (idx + 1, cur_line, depth))

    steps = _unfold(_step, (pos, line, 1))
    return steps[-1] if steps else (pos, line)


def _scan_quoted_string(source: str, pos: int, line: int) -> tuple[int, int]:
    """Scan past a double-quoted string starting right after the opening `"`."""

    def _step(state: tuple[int, int, bool]) -> tuple[tuple[int, int], tuple[int, int, bool]] | None:
        idx, cur_line, done = state
        if done or idx >= len(source):
            return None
        ch = source[idx]
        if ch == "\\":
            nxt = min(idx + 2, len(source))
            end_line = cur_line + source.count("\n", idx, nxt)
            return ((nxt, end_line), (nxt, end_line, False))
        if source.startswith("${", idx):
            end_idx, end_line = _scan_interpolation(source, idx + 2, cur_line)
            return ((end_idx, end_line), (end_idx, end_line, False))
        if ch == '"':
            return ((idx + 1, cur_line), (idx + 1, cur_line, True))
        if ch == "\n":
            return ((idx + 1, cur_line + 1), (idx + 1, cur_line + 1, False))
        return ((idx + 1, cur_line), (idx + 1, cur_line, False))

    steps = _unfold(_step, (pos, line, False))
    return steps[-1] if steps else (pos, line)


def _scan_indented_string(source: str, pos: int, line: int) -> tuple[int, int]:
    """Scan past an indented string starting right after the opening `''`."""

    def _step(state: tuple[int, int, bool]) -> tuple[tuple[int, int], tuple[int, int, bool]] | None:
        idx, cur_line, done = state
        if done or idx >= len(source):
            return None
        if source.startswith("'''", idx) or source.startswith("''$", idx):
            return ((idx + 3, cur_line), (idx + 3, cur_line, False))
        if source.startswith("''\\", idx):
            nxt = min(idx + 4, len(source))
            end_line = cur_line + source.count("\n", idx, nxt)
            return ((nxt, end_line), (nxt, end_line, False))
        if source.startswith("${", idx):
            end_idx, end_line = _scan_interpolation(source, idx + 2, cur_line)
            return ((end_idx, end_line), (end_idx, end_line, False))
        if source.startswith("''", idx):
            return ((idx + 2, cur_line), (idx + 2, cur_line, True))
        if source[idx] == "\n":
            return ((idx + 1, cur_line + 1), (idx + 1, cur_line + 1, False))
        return ((idx + 1, cur_line), (idx + 1, cur_line, False))

    steps = _unfold(_step, (pos, line, False))
    return steps[-1] if steps else (pos, line)


def _skip_whitespace(source: str, pos: int, line: int) -> tuple[int, int]:
    """Advance past spaces, tabs, carriage returns, and newlines."""
    ws_match = re.match(r"[ \t\r\n]+", source[pos:])
    if not ws_match:
        return (pos, line)
    matched = ws_match.group(0)
    return (pos + len(matched), line + matched.count("\n"))


def _next_token(source: str, state: tuple[int, int]) -> tuple[Token, tuple[int, int]] | None:
    pos, line = _skip_whitespace(source, state[0], state[1])
    if pos >= len(source):
        return None
    ch = source[pos]

    if ch == "#":
        nl = source.find("\n", pos)
        end = len(source) if nl == -1 else nl
        return (Token("COMMENT", source[pos:end], line, line), (end, line))

    if source.startswith("/*", pos):
        close = source.find("*/", pos + 2)
        end = len(source) if close == -1 else close + 2
        end_line = line + source.count("\n", pos, end)
        return (Token("COMMENT", source[pos:end], line, end_line), (end, end_line))

    if source.startswith("''", pos):
        end, end_line = _scan_indented_string(source, pos + 2, line)
        body = source[pos + 2 : end - 2] if end >= pos + 4 and source[end - 2 : end] == "''" else source[pos + 2 : end]
        return (Token("INDENT_STRING", body, line, end_line), (end, end_line))

    if ch == '"':
        end, end_line = _scan_quoted_string(source, pos + 1, line)
        body = source[pos + 1 : end - 1] if end >= pos + 2 and source[end - 1] == '"' else source[pos + 1 : end]
        return (Token("STRING", body, line, end_line), (end, end_line))

    if ch == "{":
        return (Token("LBRACE", "{", line, line), (pos + 1, line))
    if ch == "}":
        return (Token("RBRACE", "}", line, line), (pos + 1, line))
    if ch == "(":
        return (Token("LPAREN", "(", line, line), (pos + 1, line))
    if ch == ")":
        return (Token("RPAREN", ")", line, line), (pos + 1, line))
    if ch == "=" and not source.startswith("==", pos):
        return (Token("EQ", "=", line, line), (pos + 1, line))
    if ch == ".":
        return (Token("DOT", ".", line, line), (pos + 1, line))
    if ch == ";":
        return (Token("SEMI", ";", line, line), (pos + 1, line))

    ident_match = IDENT_RE.match(source, pos)
    if ident_match:
        end = ident_match.end()
        return (Token("IDENT", ident_match.group(0), line, line), (end, line))

    return (Token("OTHER", ch, line, line), (pos + 1, line))


def tokenize(source: str) -> tuple[Token, ...]:
    """Tokenize Nix source text into an immutable tuple of Tokens."""
    return _unfold(lambda st: _next_token(source, st), (0, 1))


def count_indented_string_lines(body: str) -> int:
    """Count logical lines in a Nix indented string (''...'')."""
    if not body:
        return 0
    lines = body.split("\n")
    without_leading = lines[1:] if len(lines) > 1 and lines[0].strip() == "" else lines
    trimmed = (
        without_leading[:-1]
        if len(without_leading) > 1 and without_leading[-1].strip() == ""
        else without_leading
    )
    if len(trimmed) == 1 and trimmed[0].strip() == "":
        return 0
    return len(trimmed)


def count_quoted_string_lines(body: str) -> int:
    """Count logical lines in a Nix double-quoted string."""
    if not body:
        return 0
    return len(body.split("\n"))


def count_string_lines(token: Token) -> int:
    if token.kind == "INDENT_STRING":
        return count_indented_string_lines(token.value)
    if token.kind == "STRING":
        return count_quoted_string_lines(token.value)
    return 0


def _collect_allow_lines(source: str, tokens: tuple[Token, ...]) -> frozenset[int]:
    """Return 1-based line numbers directly annotated with `# no-inline-nix-files: allow`."""
    comment_lines = frozenset(
        tok.line for tok in tokens if tok.kind == "COMMENT" and ALLOW_COMMENT_RE.search(tok.value)
    )
    if not comment_lines:
        return frozenset()

    raw_lines = source.splitlines()

    def _target_lines_for(comment_line: int) -> frozenset[int]:
        # Allow the comment's own line (inline trailing comment), plus the next
        # non-comment, non-blank code line immediately following a comment block.
        next_code_line = next(
            (
                ln
                for ln in range(comment_line + 1, len(raw_lines) + 1)
                if raw_lines[ln - 1].strip() != "" and not raw_lines[ln - 1].lstrip().startswith("#")
            ),
            None,
        )
        # Only attach to next_code_line if there are no blank lines separating them.
        if next_code_line is not None and all(
            raw_lines[ln - 1].lstrip().startswith("#") for ln in range(comment_line, next_code_line)
        ):
            return frozenset({comment_line, next_code_line})
        return frozenset({comment_line})

    return frozenset().union(*(_target_lines_for(ln) for ln in comment_lines))


def _match_delimiters(
    tokens: tuple[Token, ...],
    open_kind: str,
    close_kind: str,
) -> dict[int, int]:
    """Map each opening delimiter token index to its matching closing index."""

    def _step(
        acc: tuple[tuple[int, ...], tuple[tuple[int, int], ...]],
        indexed: tuple[int, Token],
    ) -> tuple[tuple[int, ...], tuple[tuple[int, int], ...]]:
        stack, pairs = acc
        idx, tok = indexed
        if tok.kind == open_kind:
            return (stack + (idx,), pairs)
        if tok.kind == close_kind and stack:
            return (stack[:-1], pairs + ((stack[-1], idx),))
        return acc

    _, pairs = reduce(_step, enumerate(tokens), ((), ()))
    return dict(pairs)


def _statement_start_line(tokens: tuple[Token, ...], lbrace_idx: int) -> int:
    """Find the starting line of the statement/expression owning an `{`."""
    lbrace_line = tokens[lbrace_idx].line
    # Walk backwards until a statement boundary (; { } )) or start of file.
    boundary = next(
        (
            i
            for i in range(lbrace_idx - 1, -1, -1)
            if tokens[i].kind in {"SEMI", "LBRACE", "RBRACE", "RPAREN"}
        ),
        -1,
    )
    start_idx = boundary + 1
    return tokens[start_idx].line if start_idx <= lbrace_idx else lbrace_line


def _collect_allow_ranges(
    code_tokens: tuple[Token, ...],
    brace_pairs: dict[int, int],
    allow_lines: frozenset[int],
) -> tuple[tuple[int, int], ...]:
    """Return inclusive (start_line, end_line) ranges for annotated `{ ... }` blocks."""
    return tuple(
        (_statement_start_line(code_tokens, open_idx), code_tokens[close_idx].end_line)
        for open_idx, close_idx in brace_pairs.items()
        if (
            code_tokens[open_idx].line in allow_lines
            or _statement_start_line(code_tokens, open_idx) in allow_lines
        )
    )


def _is_allowed(
    lines: tuple[int, ...],
    allow_lines: frozenset[int],
    allow_ranges: tuple[tuple[int, int], ...],
) -> bool:
    return any(
        ln in allow_lines or any(start <= ln <= end for start, end in allow_ranges)
        for ln in lines
    )


def _skip_arg(
    code_tokens: tuple[Token, ...],
    idx: int,
    paren_pairs: dict[int, int],
) -> int | None:
    """Skip one Nix function argument expression (the filename argument) and return next index."""
    if idx >= len(code_tokens):
        return None
    tok = code_tokens[idx]
    if tok.kind in {"STRING", "INDENT_STRING"}:
        return idx + 1
    if tok.kind == "LPAREN" and idx in paren_pairs:
        return paren_pairs[idx] + 1
    if tok.kind == "IDENT":
        # Consume dotted attribute path like `pkg.name`.
        def _advance(cur: int) -> int:
            return (
                _advance(cur + 2)
                if cur + 2 < len(code_tokens)
                and code_tokens[cur + 1].kind == "DOT"
                and code_tokens[cur + 2].kind in {"IDENT", "STRING"}
                else cur + 1
            )

        return _advance(idx)
    return None


def _top_level_text_assignments(
    code_tokens: tuple[Token, ...],
    open_idx: int,
    close_idx: int,
    brace_pairs: dict[int, int],
) -> tuple[tuple[int, int], ...]:
    """Find `(text_ident_idx, string_tok_idx)` for top-level `text = <string>` inside `{ ... }`."""

    def _step(idx: int) -> tuple[tuple[int, int] | None, int] | None:
        if idx >= close_idx:
            return None
        tok = code_tokens[idx]
        if tok.kind == "LBRACE" and idx in brace_pairs:
            return (None, brace_pairs[idx] + 1)
        if (
            tok.kind == "IDENT"
            and tok.value == "text"
            and idx + 2 < close_idx
            and code_tokens[idx + 1].kind == "EQ"
            and code_tokens[idx + 2].kind in {"INDENT_STRING", "STRING"}
        ):
            return ((idx, idx + 2), idx + 3)
        return (None, idx + 1)

    return tuple(item for item in _unfold(_step, open_idx + 1) if item is not None)


def check_source(
    path: str,
    source: str,
    max_lines: int = DEFAULT_MAX_LINES,
) -> tuple[Violation, ...]:
    """Check a single Nix source string and return all Violations."""
    tokens = tokenize(source)
    code_tokens = tuple(tok for tok in tokens if tok.kind != "COMMENT")
    allow_lines = _collect_allow_lines(source, tokens)
    brace_pairs = _match_delimiters(code_tokens, "LBRACE", "RBRACE")
    paren_pairs = _match_delimiters(code_tokens, "LPAREN", "RPAREN")
    allow_ranges = _collect_allow_ranges(code_tokens, brace_pairs, allow_lines)

    # 1. Positional builders: writeText, writeShellScript*
    def _positional_violation(idx: int, tok: Token) -> Violation | None:
        if tok.kind != "IDENT" or not POSITIONAL_BUILDER_RE.match(tok.value):
            return None
        after_name = _skip_arg(code_tokens, idx + 1, paren_pairs)
        if after_name is None or after_name >= len(code_tokens):
            return None
        str_tok = code_tokens[after_name]
        if str_tok.kind not in {"INDENT_STRING", "STRING"}:
            return None
        line_count = count_string_lines(str_tok)
        if line_count <= max_lines:
            return None
        if _is_allowed((tok.line, str_tok.line), allow_lines, allow_ranges):
            return None
        return Violation(
            path=path,
            line=tok.line,
            construct=tok.value,
            line_count=line_count,
            max_lines=max_lines,
        )

    positional_violations = tuple(
        v
        for idx, tok in enumerate(code_tokens)
        if (v := _positional_violation(idx, tok)) is not None
    )

    # 2. Attrset builders: writeTextFile, writeShellApplication
    attrset_matches = tuple(
        (tok, text_idx, str_idx)
        for idx, tok in enumerate(code_tokens)
        if tok.kind == "IDENT"
        and ATTRSET_BUILDER_RE.match(tok.value)
        and idx + 1 < len(code_tokens)
        and code_tokens[idx + 1].kind == "LBRACE"
        and (idx + 1) in brace_pairs
        for text_idx, str_idx in _top_level_text_assignments(
            code_tokens, idx + 1, brace_pairs[idx + 1], brace_pairs
        )
    )

    handled_text_indices = frozenset(text_idx for _, text_idx, _ in attrset_matches)

    attrset_violations = tuple(
        Violation(
            path=path,
            line=code_tokens[text_idx].line,
            construct=builder_tok.value,
            line_count=count_string_lines(code_tokens[str_idx]),
            max_lines=max_lines,
        )
        for builder_tok, text_idx, str_idx in attrset_matches
        if count_string_lines(code_tokens[str_idx]) > max_lines
        and not _is_allowed(
            (builder_tok.line, code_tokens[text_idx].line, code_tokens[str_idx].line),
            allow_lines,
            allow_ranges,
        )
    )

    # 3. File attribute assignments: *.text = ''...'' and { text = ''...''; }
    def _text_attr_violation(idx: int, tok: Token) -> Violation | None:
        if idx in handled_text_indices:
            return None
        if tok.kind != "IDENT" or tok.value != "text":
            return None
        if idx + 2 >= len(code_tokens) or code_tokens[idx + 1].kind != "EQ":
            return None
        str_tok = code_tokens[idx + 2]
        if str_tok.kind not in {"INDENT_STRING", "STRING"}:
            return None
        line_count = count_string_lines(str_tok)
        if line_count <= max_lines:
            return None
        is_dotted = idx > 0 and code_tokens[idx - 1].kind == "DOT"
        construct = "*.text" if is_dotted else "text"
        if _is_allowed((tok.line, str_tok.line), allow_lines, allow_ranges):
            return None
        return Violation(
            path=path,
            line=tok.line,
            construct=construct,
            line_count=line_count,
            max_lines=max_lines,
        )

    text_attr_violations = tuple(
        v
        for idx, tok in enumerate(code_tokens)
        if (v := _text_attr_violation(idx, tok)) is not None
    )

    return tuple(
        sorted(
            positional_violations + attrset_violations + text_attr_violations,
            key=lambda v: (v.line, v.construct),
        )
    )


def _matches_any_glob(rel_posix: str, patterns: tuple[str, ...]) -> bool:
    return any(
        fnmatch(rel_posix, pat)
        or (pat.endswith("/**") and (rel_posix == pat[:-3] or rel_posix.startswith(pat[:-2])))
        for pat in patterns
    )


def collect_nix_files(
    targets: tuple[Path, ...],
    excludes: tuple[str, ...],
) -> tuple[tuple[Path, str], ...]:
    """Collect (file_path, display_path) pairs for all target files and directories."""

    def _from_target(target: Path) -> tuple[tuple[Path, str], ...]:
        if target.is_file():
            return ((target, str(target)),)
        if not target.is_dir():
            return ()
        return tuple(
            (p, p.relative_to(target).as_posix())
            for p in sorted(target.rglob("*.nix"))
            if p.is_file()
            and not any(part in INTERNAL_SKIP_DIRS for part in p.relative_to(target).parts)
            and not _matches_any_glob(p.relative_to(target).as_posix(), excludes)
        )

    return tuple(pair for target in targets for pair in _from_target(target))


def parse_args(argv: tuple[str, ...]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="no-inline-nix-files",
        description="Reject multi-line inline files embedded in Nix expressions.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        default=["."],
        help="Files or directories to scan (default: current directory).",
    )
    parser.add_argument(
        "--max-lines",
        type=int,
        default=DEFAULT_MAX_LINES,
        help=f"Maximum allowed logical lines for inline wrappers (default: {DEFAULT_MAX_LINES}).",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Glob pattern (relative to scanned directory) to exclude; repeatable.",
    )
    parser.add_argument(
        "--no-default-excludes",
        action="store_true",
        help="Disable default exclusions (tests/**).",
    )
    return parser.parse_args(argv)


def main(argv: tuple[str, ...] | None = None) -> int:
    args = parse_args(tuple(sys.argv[1:]) if argv is None else argv)
    base_excludes = () if args.no_default_excludes else DEFAULT_EXCLUDES
    excludes = base_excludes + tuple(args.exclude)
    targets = tuple(Path(p) for p in args.paths)

    missing = tuple(t for t in targets if not t.exists())
    if missing:
        for path in missing:
            print(f"no-inline-nix-files: path not found: {path}", file=sys.stderr)
        return 2

    files = collect_nix_files(targets, excludes)
    violations = tuple(
        violation
        for file_path, display_path in files
        for violation in check_source(
            display_path,
            file_path.read_text(encoding="utf-8"),
            max_lines=args.max_lines,
        )
    )

    for violation in violations:
        print(violation.format(), file=sys.stderr)

    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
