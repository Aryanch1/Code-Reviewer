# Code Reviewer

A Claude Skill that reviews code for bugs, security issues, style and
readability problems, and performance notes, with a concrete fix for
every finding. It also ships a small Python helper, `quick_scan.py`, that
runs a fast pattern-based first pass over Python files.

Author: Aryanmouli Cherupalli

## Who it helps

- Developers who want a second pair of eyes before they commit or open
  a pull request.
- Beginners who want to learn why a pattern is risky, not just that it
  is flagged: every finding explains the problem, why it matters, and
  shows corrected code.
- Small teams with no dedicated reviewer, who need a consistent review
  format every time: summary, findings grouped by severity (Critical,
  Important, Minor) with file and line, a fix for each, performance
  notes, and a clear verdict.

## What the skill does

The skill in `SKILL.md` reviews in passes, in this order:

1. Understand the code's intent
2. Correctness and bug pass (edge cases, shared state, swallowed errors)
3. Security pass (secrets, injection, shell commands, eval, unsafe paths)
4. Style and readability pass (names, dead code, leftover markers)
5. Performance notes (only costs that matter at the code's real scale)
6. Fixes: the smallest corrected code for every finding

Its honesty rules are part of the package: never invent an issue, say so
plainly when code is clean, never claim code was run when it was not,
and flag uncertainty instead of hiding it.

## Install and use the skill

1. Copy this folder (or just `SKILL.md`) into your Claude skills
   directory, keeping the folder name `code-reviewer`.
2. Start a conversation and say `/code-reviewer`, or use plain words:
   "review this code", "check this code for bugs", "is this code safe".
   Then paste the code or name the file.
3. Ask "what does code-reviewer do" or "code-reviewer help" at any time
   for a short summary of the skill.

## Run the checker

`tools/quick_scan.py` uses only the Python standard library. Python 3.10
or newer is enough; there is nothing to install.

```bash
python3 tools/quick_scan.py examples/flawed_sample.py
python3 tools/quick_scan.py path/to/your_file.py
python3 tools/quick_scan.py path/to/a_directory/
```

It prints one finding per line as `file:line: [rule] message`, then a
count line. Exit code is 1 when findings are reported, 0 when the scan
is clean, and 2 on a usage or file error.

Rules checked: `hardcoded-secret`, `eval-exec`, `bare-except`,
`mutable-default`, `sql-formatting`, `shell-true`, and `todo-fixme`.

Real output on the bundled example:

```text
examples/flawed_sample.py:10: [hardcoded-secret] Possible hardcoded secret assigned a string literal. Load secrets from the environment or a secret store instead.
examples/flawed_sample.py:13: [mutable-default] Mutable default argument ([], {}, or set()) is created once and shared across every call. Default to None and create the object inside the function.
examples/flawed_sample.py:20: [sql-formatting] SQL built with string formatting can allow SQL injection. Use a parameterized query with placeholders and let the database driver bind the values.
examples/flawed_sample.py:26: [todo-fixme] Unfinished work marker (TODO/FIXME) left in the code. Finish it or track it in an issue instead.
examples/flawed_sample.py:27: [shell-true] shell=True passes the command through a shell, so shell metacharacters in the arguments can run extra commands. Pass a list of arguments with shell=False instead.
examples/flawed_sample.py:31: [eval-exec] eval()/exec() runs a string as code. If any part of that string comes from a user, it is code injection. Use a parser or a lookup table instead.
examples/flawed_sample.py:38: [bare-except] Bare 'except:' catches everything, including KeyboardInterrupt and real bugs, and hides them. Name the exception you expect.
7 finding(s) in 1 file(s) scanned.
```

### Limits of the checker, stated plainly

`quick_scan.py` is pattern based. It reads source lines with regular
expressions; it does not parse, type check, or run the code. It will
miss real problems (for example a query built across several lines, or
a secret assembled at runtime) and it can flag code that turns out to
be safe. It is a first pass that points at lines worth a human look,
not a replacement for a real linter, a type checker, or a security
audit. The skill's review passes exist for exactly that reason.

## Worked example

- `examples/flawed_sample.py` — a small Python file with deliberate
  flaws (a hardcoded password, a mutable default, SQL string
  formatting, a TODO, `shell=True`, `eval`, and a bare `except`).
- `examples/review.md` — the full code review of that file, produced by
  following the skill, in the skill's exact output format.

## Tests

Tests live in `tests/test_quick_scan.py` and use the standard library
`unittest` framework, so they also run unchanged under pytest. Every
rule has at least one positive case (the pattern is flagged) and one
negative case (safe code that must not be flagged).

```bash
python3 -m unittest discover -s tests -v
```

Real test output (2026-12-10):

```text
Ran 29 tests in 0.002s

OK
```

All 29 tests pass: 27 rule cases (positive and negative for each of the
seven rules) plus 2 tests for the finding shape and for clean code
producing no findings.

## Architecture

```text
code-reviewer/
├── SKILL.md                  the skill: triggers, workflow, output format, honesty rules
├── tools/
│   └── quick_scan.py         stdlib-only pattern checker (scan_source, scan_file, CLI)
├── tests/
│   └── test_quick_scan.py    unittest suite, one positive and negative case per rule
├── examples/
│   ├── flawed_sample.py      deliberately flawed sample input
│   └── review.md             the skill's full review of that sample
├── LICENSE                   MIT
└── README.md
```

The checker is one file with no dependencies on the skill, and the
skill does not depend on the checker: the scanner is an optional first
pass whose findings the review must confirm by reading the code.

## License

MIT License. Copyright (c) 2026 Aryanmouli Cherupalli. See `LICENSE`.
