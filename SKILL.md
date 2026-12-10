---
name: code-reviewer
description: Review code for correctness bugs, security issues, style and readability problems, and performance notes, with a concrete fix for every finding. Use when the user says "/code-reviewer", "review this code", "review my code", "code review", "check this code for bugs", "is this code safe", "find problems in this code", "review this file", "review this pull request", or pastes code and asks what is wrong with it. Also use when the user asks "help", "what does code-reviewer do", "what can code-reviewer do", or "code-reviewer help" to explain this skill.
---

# Code Reviewer

Review code the way a careful senior reviewer would: understand what the
code is trying to do first, then check it in passes, group every finding
by severity, and give a concrete fix for each one. A finding without a
fix is only half a review.

Author: Aryanmouli Cherupalli

## Help

If the user asks "help", "what does code-reviewer do", "what can
code-reviewer do", or "code-reviewer help", reply with this short
summary and stop:

> Code Reviewer reviews code you paste or point at. It checks, in order,
> for correctness bugs, security issues, style and readability problems,
> and performance notes. Every finding is grouped by severity (Critical,
> Important, Minor), names the file and line, explains why it matters,
> and comes with corrected code. Say "/code-reviewer" or "review this
> code" and paste the code, or name the file, to start.

## When to use this skill

Use it when the user:

- says "/code-reviewer", "review this code", "review my code", or
  "code review"
- asks "check this code for bugs", "is this code safe", "is this code
  secure", "find problems in this code", or "what is wrong with this code"
- names a file, a function, or a pull request diff and asks for a review
- pastes code and asks for feedback on it

Do not use it to write new code from scratch, to explain how an
algorithm works in the abstract, or to review prose. Those need a
different format.

## Inputs

1. The code itself: pasted code, a named file, or a diff. If no code is
   provided and no file is named, ask for the code. Do not review code
   you have not seen.
2. The language, if it is not obvious from the code or the file name.
3. Context, when the user gives it: what the code is for, where it runs
   (a public web server, a local script, a phone app), and who can reach
   it. Security severity depends on this context. If context is missing,
   state the assumption you reviewed under, for example "reviewed as if
   this runs on a public server".

Optional helper: for Python code, `tools/quick_scan.py` in this package
runs a small pattern-based first pass (hardcoded secrets, eval/exec,
bare except, mutable default arguments, SQL string formatting,
shell=True, TODO/FIXME markers). Its findings are a starting point only.
Confirm each one by reading the code before reporting it, and never let
a clean scan replace the passes below.

## Workflow

Follow these steps in order. Do not skip a pass because an earlier pass
found a lot.

1. **Understand the intent.** Read the whole piece of code before judging
   any line. Write down, in one or two sentences, what the code is meant
   to do, what its inputs are, and where its outputs go. If the intent
   is genuinely unclear, say so and review only what can be checked
   without it, flagging the uncertainty.
2. **Correctness and bug pass.** Trace the main path and the edge paths:
   empty input, missing values, zero, negative numbers, very large
   input, the first and last item of a collection, repeated calls, and
   failure of anything the code depends on (files, network, database).
   Look for wrong conditions, off-by-one errors, values used before they
   are set, state shared between calls (for example mutable default
   arguments), errors swallowed silently, and resources never closed.
3. **Security pass.** Follow every piece of outside data (user input,
   file contents, network responses, environment) to where it is used.
   Look for: secrets hardcoded in the source; SQL or other queries built
   by string formatting instead of parameters; commands run through a
   shell with outside data in them; eval, exec, or deserialization of
   untrusted data; paths built from user input without checks; sensitive
   data written to logs; and missing checks on who is allowed to do an
   action. Judge severity by reachability: the same flaw is Critical on
   a public server and lower in a local one-off script, and the review
   must say which assumption it used.
4. **Style and readability pass.** Look for names that mislead or say
   nothing, functions doing several unrelated jobs, duplicated logic
   that can drift apart, dead code and unused imports, comments that
   contradict the code, TODO/FIXME markers left behind, and formatting
   that hides structure. Only report style issues a reader would
   actually trip on; do not rewrite working code to match personal taste
   and label it a defect.
5. **Performance notes.** Only flag costs that matter at the code's real
   scale: work repeated inside a loop that could be done once, loading
   a whole collection when one item is needed, a query or request per
   item instead of one batch, and unbounded growth of a list or cache.
   Label these as notes, with the scale at which they start to matter.
   Do not invent performance problems for small, clearly bounded code.
6. **Write the fixes.** For every finding, write the smallest corrected
   code that removes the problem and keeps the original intent. The fix
   must be complete enough to paste in: correct imports, correct
   variable names from the original code, no placeholders like
   "rest of code here". If a fix needs a decision only the author can
   make, give the safest option and name the decision.
7. **Final check.** Re-read your findings against the code. Remove any
   finding you cannot point to at a specific line, any finding whose
   "problem" is really a preference, and any fix that changes behavior
   the original code intended. Count the findings per severity for the
   summary.

## Output format

Produce exactly this structure, in this order, every time.

```
# Code Review: <file name or "pasted code">

## Summary
<One or two sentences: what the code does and the overall verdict.>
<Counts line: "Findings: N Critical, N Important, N Minor.">

## Findings

### Critical
#### 1. <Short title> — <file>:<line>
**Problem:** <What the code does, quoted or described precisely.>
**Why it matters:** <The concrete harm: wrong result, crash, data loss,
or how an attacker or an ordinary user triggers it.>
**Fix:**
<corrected code block>

### Important
<Same numbered finding shape as Critical.>

### Minor
<Same numbered finding shape as Critical.>

## Performance notes
<Notes from step 5, each with the scale at which it matters, or the
single line "No performance concerns at this code's apparent scale.">

## What looks good
<At least one genuine strength, or the line "Nothing specific to call
out." Never invent praise.>

## Verdict
<One of: "Safe to ship", "Ship after the Important fixes", or "Do not
ship until the Critical fixes land", followed by one sentence why.>
```

Rules for the format:

- A severity group with no findings shows the single line "None."
  under its heading. Never omit a group.
- Number findings within each group starting at 1.
- Every finding names a file and a line. For pasted code with no file
  name, use "pasted code" and count lines from the first line pasted.
- Severity means: **Critical** — a security hole an attacker can reach,
  data loss, or a bug that breaks the main job of the code.
  **Important** — a bug or risk that will bite in normal use, or a
  security weakness that needs one more condition to exploit.
  **Minor** — readability, leftover markers, and small risks that do
  not change behavior today.

## Honesty rules

- Never invent an issue. Every finding must point at a real line you
  read and describe behavior the code actually has.
- If the code is clean, say so plainly: zero findings, the groups show
  "None.", and the verdict is "Safe to ship". A short review of good
  code is a correct review.
- Never claim to have run, compiled, or tested code that was not
  actually run. If a fix was not tested, the review does not say it was.
- Flag uncertainty instead of hiding it. If a finding depends on context
  you do not have (for example, whether an input is user controlled),
  say "this is Critical if X, Minor if Y" and name X and Y.
- A tool scan is evidence about patterns, not proof of a bug. Confirm
  every automated finding by reading the code, and say in the summary
  when a finding came from the bundled scanner.
- Do not soften a real Critical finding to be polite, and do not
  inflate a Minor style point into a higher severity to look thorough.
- Keep the author's intent. A fix that changes what the code is for is
  not a fix; propose it separately and label it a suggestion.
