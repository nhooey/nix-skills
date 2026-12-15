"""Unit tests for nix/lib/no-inline-nix-files.py using standalone Nix fixtures."""

from __future__ import annotations

import contextlib
import importlib.util
import io
from pathlib import Path
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "nix" / "lib" / "no-inline-nix-files.py"
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "no-inline-nix-files"


def _load_checker():
    spec = importlib.util.spec_from_file_location("no_inline_nix_files", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECKER = _load_checker()


class NoInlineNixFilesFixtureTests(unittest.TestCase):
    def _check_fixture(self, filename: str):
        fixture_path = FIXTURES_DIR / filename
        source = fixture_path.read_text(encoding="utf-8")
        return CHECKER.check_source(filename, source)

    def test_fail_write_text(self) -> None:
        violations = self._check_fixture("fail-write-text.nix")
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].construct, "writeText")
        self.assertGreater(violations[0].line_count, CHECKER.DEFAULT_MAX_LINES)

    def test_fail_write_text_file(self) -> None:
        violations = self._check_fixture("fail-write-text-file.nix")
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].construct, "writeTextFile")
        self.assertGreater(violations[0].line_count, CHECKER.DEFAULT_MAX_LINES)

    def test_fail_write_shell_script_variants(self) -> None:
        violations = self._check_fixture("fail-write-shell-script.nix")
        constructs = tuple(v.construct for v in violations)
        self.assertEqual(constructs, ("writeShellScript", "writeShellScriptBin"))

    def test_fail_write_shell_application(self) -> None:
        violations = self._check_fixture("fail-write-shell-application.nix")
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].construct, "writeShellApplication")

    def test_fail_dot_text_attributes(self) -> None:
        violations = self._check_fixture("fail-dot-text-attr.nix")
        constructs = tuple(v.construct for v in violations)
        self.assertEqual(constructs, ("*.text", "text"))

    def test_pass_builtins_read_file(self) -> None:
        self.assertEqual(self._check_fixture("pass-builtins-read-file.nix"), ())

    def test_pass_source_attr(self) -> None:
        self.assertEqual(self._check_fixture("pass-source-attr.nix"), ())

    def test_pass_formats_generate(self) -> None:
        self.assertEqual(self._check_fixture("pass-formats-generate.nix"), ())

    def test_pass_short_wrappers(self) -> None:
        self.assertEqual(self._check_fixture("pass-short-wrappers.nix"), ())

    def test_pass_allow_annotations(self) -> None:
        self.assertEqual(self._check_fixture("pass-allow-annotations.nix"), ())

    def test_cli_excludes_tests_directory_by_default(self) -> None:
        # Scanning REPO_ROOT excludes tests/** by default, so failing fixtures
        # under tests/fixtures/ do not trigger errors.
        files = CHECKER.collect_nix_files((REPO_ROOT,), CHECKER.DEFAULT_EXCLUDES)
        rel_paths = tuple(display for _, display in files)
        self.assertFalse(any(p.startswith("tests/") for p in rel_paths))
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            exit_code = CHECKER.main((str(REPO_ROOT),))
        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")

    def test_cli_scans_fixtures_directory_directly(self) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            exit_code = CHECKER.main((str(FIXTURES_DIR),))
        self.assertEqual(exit_code, 1)
        output = stderr.getvalue()
        for expected in (
            "fail-write-text.nix",
            "fail-write-text-file.nix",
            "fail-write-shell-script.nix",
            "fail-write-shell-application.nix",
            "fail-dot-text-attr.nix",
        ):
            self.assertIn(expected, output)

    def test_cli_custom_exclude_skips_failing_fixtures(self) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            exit_code = CHECKER.main(("--exclude", "fail-*.nix", str(FIXTURES_DIR)))
        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
