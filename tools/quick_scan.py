#!/usr/bin/env python3
"""quick_scan.py - a small, honest, pattern-based static checker for Python.

Author: Aryanmouli Cherupalli

Scans Python source files for a small set of well-known risky patterns and
prints one finding per line in the form:

    <file>:<line>: [<rule>] <message>

Rules:
    hardcoded-secret  a password / secret / api key / token name assigned a
                      non-empty string literal
    eval-exec         a call to eval() or exec()
    bare-except       an ``except:`` clause with no exception type
    mutable-default   a function argument defaulting to [], {}, or set()
    sql-formatting    a database execute() call, or an SQL statement, built
                      with % formatting, str.format(), an f-string, or +
    shell-true        subprocess-style call using shell=True
    todo-fixme        a TODO or FIXME marker left in the code

This tool is pattern based (regular expressions over source lines). It does
NOT parse or run the code, it is not a linter, and it is not a replacement
for a real security audit. It will miss real problems and it can flag code
that turns out to be safe. Treat every finding as a prompt to look, not as
a verdict.

Usage:
    python3 tools/quick_scan.py <file-or-directory> [...]

Exit code: 1 if any finding is reported, 0 if the scan is clean, 2 on a
usage or file error.

Standard library only. No external dependencies.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Finding:
    file: str
    line: int
    rule: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: [{self.rule}] {self.message}"


# Values that are obviously placeholders, not real secrets.
_PLACEHOLDERS = {
    "",
    "changeme",
    "change-me",
    "example",
    "placeholder",
    "todo",
    "xxx",
    "your-password-here",
}

_SECRET_RE = re.compile(
    r"""(?ix)
    \b\w*(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|
            auth[_-]?token|private[_-]?key)\w*
    \s*=\s*
    (?P<quote>["'])(?P<value>[^"']*)(?P=quote)
    """
)

_EVAL_EXEC_RE = re.compile(r"\b(?:eval|exec)\s*\(")
_BARE_EXCEPT_RE = re.compile(r"^\s*except\s*:")
_MUTABLE_DEFAULT_RE = re.compile(r"\bdef\s+\w+\s*\([^)]*=\s*(?:\[\]|\{\}|set\(\))")
_SHELL_TRUE_RE = re.compile(r"\bshell\s*=\s*True\b")
_TODO_RE = re.compile(r"\b(?:TODO|FIXME)\b")
_EXECUTE_RE = re.compile(r"\.execute\s*\(")
_SQL_KEYWORD_RE = re.compile(
    r"(?i)\b(?:select\b.+\bfrom|insert\s+into|update\b.+\bset|delete\s+from)\b"
)
_FSTRING_PREFIX_RE = re.compile(r"""\bf["']""")


def _check_line(line: str) -> list[tuple[str, str]]:
    """Return (rule, message) pairs for one source line."""
    hits: list[tuple[str, str]] = []

    secret = _SECRET_RE.search(line)
    if secret and secret.group("value").strip().lower() not in _PLACEHOLDERS:
        hits.append(
            (
                "hardcoded-secret",
                "Possible hardcoded secret assigned a string literal. "
                "Load secrets from the environment or a secret store instead.",
            )
        )

    if _EVAL_EXEC_RE.search(line):
        hits.append(
            (
                "eval-exec",
                "eval()/exec() runs a string as code. If any part of that "
                "string comes from a user, it is code injection. Use a "
                "parser or a lookup table instead.",
            )
        )

    if _BARE_EXCEPT_RE.search(line):
        hits.append(
            (
                "bare-except",
                "Bare 'except:' catches everything, including KeyboardInterrupt "
                "and real bugs, and hides them. Name the exception you expect.",
            )
        )

    if _MUTABLE_DEFAULT_RE.search(line):
        hits.append(
            (
                "mutable-default",
                "Mutable default argument ([], {}, or set()) is created once "
                "and shared across every call. Default to None and create "
                "the object inside the function.",
            )
        )

    if _is_sql_formatting(line):
        hits.append(
            (
                "sql-formatting",
                "SQL built with string formatting can allow SQL injection. "
                "Use a parameterized query with placeholders and let the "
                "database driver bind the values.",
            )
        )

    if _SHELL_TRUE_RE.search(line):
        hits.append(
            (
                "shell-true",
                "shell=True passes the command through a shell, so shell "
                "metacharacters in the arguments can run extra commands. "
                "Pass a list of arguments with shell=False instead.",
            )
        )

    if _TODO_RE.search(line):
        hits.append(
            (
                "todo-fixme",
                "Unfinished work marker (TODO/FIXME) left in the code. "
                "Finish it or track it in an issue instead.",
            )
        )

    return hits


def _is_sql_formatting(line: str) -> bool:
    """True when a line appears to build SQL with string formatting."""
    has_format_operator = (
        "% (" in line or "%(" in line or " % " in line or ".format(" in line
    )
    if _EXECUTE_RE.search(line):
        if has_format_operator:
            return True
        # execute(f"...") with an SQL statement inside
        if _FSTRING_PREFIX_RE.search(line) and _SQL_KEYWORD_RE.search(line):
            return True
        if "+" in line and _SQL_KEYWORD_RE.search(line):
            return True
    # A bare SQL string built with formatting, even before execute() is seen.
    if _SQL_KEYWORD_RE.search(line) and (
        ".format(" in line
        or _FSTRING_PREFIX_RE.search(line)
        or has_format_operator
    ):
        return True
    return False


def scan_source(source: str, filename: str = "<string>") -> list[Finding]:
    """Scan Python source text and return a list of Finding objects."""
    findings: list[Finding] = []
    for lineno, line in enumerate(source.splitlines(), start=1):
        for rule, message in _check_line(line):
            findings.append(Finding(filename, lineno, rule, message))
    return findings


def scan_file(path: Path) -> list[Finding]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return scan_source(text, filename=str(path))


def iter_python_files(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            files.extend(sorted(p.rglob("*.py")))
        else:
            files.append(p)
    return files


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2

    files = iter_python_files(argv)
    all_findings: list[Finding] = []
    for path in files:
        if not path.is_file():
            print(f"error: no such file: {path}", file=sys.stderr)
            return 2
        all_findings.extend(scan_file(path))

    for finding in all_findings:
        print(finding)
    print(f"{len(all_findings)} finding(s) in {len(files)} file(s) scanned.")
    return 1 if all_findings else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
