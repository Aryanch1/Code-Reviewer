# Code Review: flawed_sample.py

## Summary
A small utility module with a user lookup, a report runner, a calculator helper, and a config loader. The ideas are fine, but the module carries four reachable security problems, including a hardcoded password, a SQL query built by string formatting, a shell command built from a name, and an eval of an expression string. Reviewed as if this code runs on a server other people can reach. Seven of the findings below were first flagged by the bundled scanner (`tools/quick_scan.py`, 7 findings on this file) and each one was confirmed by reading the code; the unused import is from the readability pass.
Findings: 4 Critical, 2 Important, 2 Minor.

## Findings

### Critical
#### 1. Hardcoded database password — flawed_sample.py:10
**Problem:** `DB_PASSWORD` is assigned a plain string literal in the source file. Anyone who can read the code, a backup of it, or a copy of the repository can read the password.
**Why it matters:** Source code gets shared, committed, and copied far more widely than a secret should. A leaked database password gives direct access to the data, and changing it later means changing code and redeploying instead of rotating one setting.
**Fix:**
```python
import os

DB_PASSWORD = os.environ["DB_PASSWORD"]
```

#### 2. SQL query built with string formatting — flawed_sample.py:20
**Problem:** The query in `find_user` is built with `"SELECT * FROM users WHERE name = '%s'" % username`, so the username becomes part of the SQL text itself.
**Why it matters:** A username containing a quote, for example `' OR '1'='1`, changes the meaning of the query. That is SQL injection: an attacker can read rows they should never see, and on some setups modify or delete data.
**Fix:**
```python
def find_user(conn, username):
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE name = ?", (username,)
    )
    return cursor.fetchall()
```

#### 3. Shell command built from a name, run with shell=True — flawed_sample.py:27
**Problem:** `run_report` builds one command string, `"ls reports/" + name`, and runs it with `shell=True`, so the name is interpreted by a shell.
**Why it matters:** A name like `x; rm -rf reports` does not stay a file name. The shell runs everything after the semicolon as a second command. Any caller who controls the name controls the machine the code runs on.
**Fix:**
```python
from pathlib import Path

def run_report(name):
    report_dir = Path("reports")
    return sorted(p.name for p in report_dir.iterdir() if name in p.name)
```
If an external command is truly needed, pass a list of arguments with the default `shell=False` instead of one shell string.

#### 4. eval() on an expression string — flawed_sample.py:31
**Problem:** `calculate` returns `eval(expression)`, which runs the string as Python code.
**Why it matters:** eval is not a calculator, it is the whole language. An expression like `__import__("os").system("...")` runs operating system commands. If any caller passes text a user typed, that user can run arbitrary code.
**Fix:**
```python
import ast
import operator

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}

def calculate(expression):
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.left), walk(node.right))
        raise ValueError("Only numbers and + - * / are allowed")

    return walk(ast.parse(expression, mode="eval"))
```

### Important
#### 1. Mutable default argument shared across calls — flawed_sample.py:13
**Problem:** `add_tag` declares `tags=[]`. That list is created once, when the function is defined, and the same list is reused by every call that does not pass its own.
**Why it matters:** Tags leak between unrelated calls. The second caller gets the first caller's tags in their result, which is wrong data now and a data leak if different users' tags ever mix.
**Fix:**
```python
def add_tag(tag, tags=None):
    if tags is None:
        tags = []
    tags.append(tag)
    return tags
```

#### 2. Bare except hides every failure — flawed_sample.py:38
**Problem:** `load_config` catches everything with a bare `except:` and returns None, so a missing file, a permission error, and a real bug in the reading code all look identical.
**Why it matters:** Callers cannot tell "no config yet" from "the disk is broken", and the original error is thrown away, so the failure surfaces later, somewhere else, with no trace of the cause. A bare except also catches KeyboardInterrupt.
**Fix:**
```python
def load_config(path):
    try:
        with open(path) as handle:
            return handle.read()
    except FileNotFoundError:
        return None
    except OSError:
        raise
```

### Minor
#### 1. TODO left in the code, and the validation it asks for is missing — flawed_sample.py:26
**Problem:** The comment `# TODO: validate the report name before running it` marks work that was never done, and it sits directly above the shell command in Critical finding 3.
**Why it matters:** The marker is easy to scroll past, and the missing validation is part of why that finding is exploitable. Unfinished work belongs in an issue tracker, where it cannot be forgotten, not only in a comment.
**Fix:**
```python
def run_report(name):
    if not name or "/" in name or ".." in name:
        raise ValueError("Invalid report name")
    # ... rest of the fixed function from Critical finding 3
```

#### 2. Unused import — flawed_sample.py:7
**Problem:** `sqlite3` is imported but never used; connections are passed into `find_user` by the caller.
**Why it matters:** Unused imports make readers hunt for a use that does not exist and slow down starting the module, a little. Removing it makes the real dependency, `subprocess`, stand out.
**Fix:**
```python
import subprocess
```

## Performance notes
No performance concerns at this code's apparent scale. One note for growth: `find_user` loads every matching row with `fetchall()`. If the users table grows large and matches can be many, iterate the cursor or fetch in pages instead. That matters at thousands of matching rows, not before.

## What looks good
The functions are small and each does one job, and `find_user` takes its connection as a parameter instead of opening a global one, which makes it easy to test with a temporary database.

## Verdict
Do not ship until the Critical fixes land, because three of the four Critical findings let someone who controls an input run code or queries the author never wrote, and the fourth publishes the database password to anyone who reads the source.
