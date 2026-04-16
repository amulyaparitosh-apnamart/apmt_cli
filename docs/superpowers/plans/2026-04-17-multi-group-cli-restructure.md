# Multi-group CLI Restructure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move the existing kubectl-wrapping commands from the top level of `apmt_cli` into a `kube/` subpackage, and introduce a `register(subparsers)` contract so future non-kube command groups plug in with one import + one line in `cli.py`.

**Architecture:** Each command group owns its own subpackage (`apmt_cli/<group>/`) containing `parser.py`, `commands.py`, `utils.py`, and `completion.py`. The root `cli.py` is group-agnostic — it only constructs the root parser and calls `<group>.register(subparsers)` on each. No shared helpers, no base class, no plugin discovery. Plain functions.

**Tech Stack:** Python 3.8+, `argparse`, `argcomplete`. No new dependencies. No test framework is added — this is a pure structural move with no behavior change, verified via import checks and CLI surface smoke tests.

**Spec:** `docs/superpowers/specs/2026-04-17-multi-group-cli-restructure-design.md`

---

## Preamble — read before starting

**This is a refactor with zero behavior change.** Do not "improve" any function body. Do not add type hints, logging, or helpers. Do not add a test framework. The only in-flight code changes allowed are:

1. Moving files into the `kube/` subpackage.
2. Creating `kube/__init__.py` and `kube/parser.py` with the contents shown below.
3. Shrinking `apmt_cli/cli.py` to the version shown below.
4. Fixing three stale docstrings (the exact lines are listed in Task 4).
5. Updating `README.md` and `CLAUDE.md`.

**Verification instead of TDD.** There is no pytest suite in this repo and the spec explicitly excludes adding one. For each task that changes code, the verification step is a combination of `python -c "import ..."` smoke tests and `apmt -h` / `apmt kube -h` checks. Do not set up pytest. Do not write unit tests.

**Commit atomicity.** Every commit must leave the package importable and `apmt -h` working. Task 3 is deliberately atomic (move + create new modules + rewrite `cli.py` in one commit) because any intermediate state between those pieces would break imports.

---

## File structure (what changes)

**Files created:**

- `apmt_cli/kube/__init__.py` — re-exports `register`.
- `apmt_cli/kube/parser.py` — `register(subparsers)` that attaches the `kube` subparser and its five subcommands.

**Files moved (`git mv`, no content changes in this task):**

- `apmt_cli/commands.py` → `apmt_cli/kube/commands.py`
- `apmt_cli/utils.py` → `apmt_cli/kube/utils.py`
- `apmt_cli/completion.py` → `apmt_cli/kube/completion.py`

**Files modified:**

- `apmt_cli/cli.py` — shrunk to root parser + `kube.register(subparsers)` + `run()`.
- `apmt_cli/kube/commands.py` — three-word docstring fix at lines 13 and 24 (post-move).
- `apmt_cli/kube/utils.py` — three-word docstring fix at line 45 (post-move).
- `README.md` — update invocation examples to `apmt kube …` and correct argument order.
- `CLAUDE.md` — update module paths and the architecture section to reflect the new layout.

**Files unchanged:**

- `apmt_cli/__init__.py` (stays as the single-line package marker).
- `pyproject.toml` (entry point `apmt = "apmt_cli.cli:run"` is still correct).
- `.gitignore`.

---

## Task 1: Working-tree hygiene

The session-start snapshot showed a clean tree, but by the time the spec was committed, `git status` reported local modifications to `apmt_cli/{cli,commands,completion,utils}.py` and an untracked `CLAUDE.md`. These must be resolved before any `git mv`, otherwise the moves will either carry forward unknown edits or the working-tree copy will shadow the move target.

**Files:**

- Inspect: `apmt_cli/cli.py`, `apmt_cli/commands.py`, `apmt_cli/completion.py`, `apmt_cli/utils.py`
- Inspect: `CLAUDE.md` (untracked)

- [ ] **Step 1: Check the current tree state**

Run: `git status && git diff apmt_cli/`
Expected: you should see modifications to the four files listed above and an untracked `CLAUDE.md`. Read the diff carefully.

- [ ] **Step 2: Decide with the user what to do with the modifications**

Ask the user:

1. For the `apmt_cli/*.py` modifications: should they be (a) committed as-is before the refactor starts, (b) reverted, or (c) stashed for later reapplication? The refactor in Task 3 will rewrite `cli.py` and move the other three files, so any uncommitted edits there need a decision now.
2. For untracked `CLAUDE.md`: should it be committed before the refactor (so Task 5's update lands as a real diff), discarded, or left alone?

Do not proceed until the user answers both.

- [ ] **Step 3: Apply the user's decisions**

Depending on their answer, run one of:

```bash
# (a) commit the current modifications as a separate pre-refactor commit
git add apmt_cli/cli.py apmt_cli/commands.py apmt_cli/completion.py apmt_cli/utils.py
git commit -m "chore: commit in-flight edits prior to kube subpackage restructure"

# (b) revert them
git restore apmt_cli/cli.py apmt_cli/commands.py apmt_cli/completion.py apmt_cli/utils.py

# (c) stash them (note: reapplying after Task 3 will conflict — warn the user)
git stash push -m "pre-restructure apmt_cli edits" -- apmt_cli/
```

And similarly for `CLAUDE.md` (commit, `rm`, or leave untracked).

- [ ] **Step 4: Verify the tree is in the expected state before Task 2**

Run: `git status`
Expected: the only untracked/modified items remaining are whatever the user explicitly chose to leave. All four `apmt_cli/*.py` files are either at `HEAD` (if reverted) or committed (if committed). No in-flight edits remain in the working tree for the files that Task 3 will move or rewrite.

---

## Task 2: Establish a pre-refactor baseline

Capture the CLI surface as it exists today. This is the behavior that must be preserved (modulo the `apmt X` → `apmt kube X` rename) after Task 3.

**Files:**

- None created or modified. Informational only.

- [ ] **Step 1: Install the package in editable mode**

Run: `pip install -e .`
Expected: installs cleanly; `apmt` is on `$PATH`.

- [ ] **Step 2: Record the current top-level CLI surface**

Run: `apmt -h`
Expected output (shape, not exact wording): a usage line and a `{shell,server_logs,app_logs,pods,dj}` subcommand list. Copy this output into scratch so Task 3 can diff against it.

- [ ] **Step 3: Record each current subcommand's surface**

Run each of these and note what arguments each one exposes:

```bash
apmt shell -h
apmt server_logs -h
apmt app_logs -h
apmt pods -h
apmt dj -h
```

Expected: each prints its positional and optional args. These are the surfaces that must reappear verbatim under `apmt kube <name> -h` after Task 3. The only acceptable difference is that `app_logs` currently exposes `-f/--log-file`; that must remain.

---

## Task 3: Restructure into `kube/` subpackage (atomic commit)

This is the load-bearing task. It must be a single commit: the three `git mv`s, the two new files, and the rewritten `cli.py` all land together. Any intermediate state would leave `apmt_cli.cli` unable to import (the old `cli.py` imports from `.commands` and `.completion` which no longer exist at the top level once moved).

**Files:**

- Create: `apmt_cli/kube/__init__.py`
- Create: `apmt_cli/kube/parser.py`
- Move: `apmt_cli/commands.py` → `apmt_cli/kube/commands.py`
- Move: `apmt_cli/utils.py` → `apmt_cli/kube/utils.py`
- Move: `apmt_cli/completion.py` → `apmt_cli/kube/completion.py`
- Modify: `apmt_cli/cli.py` (complete rewrite to the short version below)

- [ ] **Step 1: Create the `kube/` subpackage directory**

Run: `mkdir apmt_cli/kube`
Expected: directory created. Do not add `__init__.py` yet — it will be written in Step 4.

- [ ] **Step 2: Move the three source files with `git mv` (preserves history)**

Run:

```bash
git mv apmt_cli/commands.py   apmt_cli/kube/commands.py
git mv apmt_cli/utils.py      apmt_cli/kube/utils.py
git mv apmt_cli/completion.py apmt_cli/kube/completion.py
```

Expected: `git status` shows three renames staged.

Note on imports inside the moved files: no changes needed. Both `kube/commands.py` and `kube/completion.py` import `from .utils import …`. Since `utils.py` moves alongside them into the same package, the relative imports still resolve. Do not edit these files in this step.

- [ ] **Step 3: Verify the moved files' imports still resolve as a group**

Run (from the repo root): `python -c "from apmt_cli.kube import commands, utils, completion; print('ok')"`
Expected: prints `ok`. If it fails, stop and investigate — something in the moved files was not a clean relative import.

- [ ] **Step 4: Write `apmt_cli/kube/__init__.py`**

Create the file with exactly this content:

```python
from .parser import register

__all__ = ["register"]
```

- [ ] **Step 5: Write `apmt_cli/kube/parser.py`**

Create the file with exactly this content:

```python
import argparse

from .commands import (
    django_command,
    exec_shell,
    list_pods,
    stream_app_logs,
    stream_server_logs,
)
from .completion import app_label_completer, namespace_completer


def register(subparsers) -> None:
    """Attach the `kube` subparser (and its subcommands) to the root parser."""
    kube = subparsers.add_parser("kube", help="Kubernetes pod operations")
    kube_sub = kube.add_subparsers(dest="kube_command", required=True)

    # Parent parser holding the common (namespace, app_label) positional args.
    pod_parent = argparse.ArgumentParser(add_help=False)
    pod_parent.add_argument(
        "namespace", help="Kubernetes namespace, e.g. uat",
    ).completer = namespace_completer                                                               # type: ignore[attr-defined]
    pod_parent.add_argument(
        "app_label", help="App label, e.g. samaan-api",
    ).completer = app_label_completer                                                               # type: ignore[attr-defined]

    # shell
    shell_parser = kube_sub.add_parser(
        "shell", parents=[pod_parent], help="Open shell in pod")
    shell_parser.set_defaults(
        func=lambda args: exec_shell(args.namespace, args.app_label))

    # server_logs
    server_logs_parser = kube_sub.add_parser(
        "server_logs", parents=[pod_parent], help="Stream logs from pod")
    server_logs_parser.set_defaults(
        func=lambda args: stream_server_logs(args.namespace, args.app_label))

    # app_logs
    app_logs_parser = kube_sub.add_parser(
        "app_logs", parents=[pod_parent], help="Stream logs from django app")
    app_logs_parser.add_argument(
        "-f", "--log-file",
        dest="log_file",
        help="Location of the log file inside the pod.",
        default="logs/info_log.log",
    )
    app_logs_parser.set_defaults(
        func=lambda args: stream_app_logs(args.namespace, args.app_label, args.log_file))

    # pods — does NOT use pod_parent because app_label is optional here
    pods_parser = kube_sub.add_parser("pods", help="List pods in namespace")
    pods_parser.add_argument(
        "namespace", help="Kubernetes namespace, e.g. uat",
    ).completer = namespace_completer                                                               # type: ignore[attr-defined]
    pods_parser.add_argument(
        "app_label", nargs="?", default=None,
        help="App label, e.g. samaan-api (OPTIONAL)",
    ).completer = app_label_completer                                                               # type: ignore[attr-defined]
    pods_parser.set_defaults(
        func=lambda args: list_pods(args.namespace, args.app_label))

    # dj (django management command)
    django_parser = kube_sub.add_parser(
        "dj", parents=[pod_parent], help="Execute django command")
    django_parser.add_argument(
        "django_command", nargs="*",
        help="django command to execute, e.g. shell",
    )
    django_parser.set_defaults(
        func=lambda args: django_command(args.namespace, args.app_label, args.django_command))
```

This is the body of today's `make_parser()` from `apmt_cli/cli.py`, with one structural change: the five subcommands are now children of a new `kube` subparser rather than of the root subparser. Every other detail (argument names, `nargs`, defaults, help text, completer attachment, `set_defaults(func=…)`) is preserved verbatim.

- [ ] **Step 6: Rewrite `apmt_cli/cli.py`**

Replace the entire file with exactly this content:

```python
# PYTHON_ARGCOMPLETE_OK
import argparse
import sys

import argcomplete

from . import kube


def make_parser():
    """Create and configure the root CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="apmt CLI utility.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    kube.register(subparsers)
    # Future groups register here, e.g.:
    #   from . import git
    #   git.register(subparsers)

    argcomplete.autocomplete(parser)
    return parser


def run():
    parser = make_parser()
    try:
        args = parser.parse_args()
        args.func(args)
    except KeyboardInterrupt:
        print("\nOperation cancelled by user.", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    run()
```

Important: keep the `# PYTHON_ARGCOMPLETE_OK` marker as the first line — argcomplete scans for it when resolving the entry point.

- [ ] **Step 7: Verify imports resolve end-to-end**

Run: `python -c "from apmt_cli.cli import make_parser; p = make_parser(); print('ok')"`
Expected: prints `ok`. If it raises, do not proceed — read the traceback and fix the broken import.

- [ ] **Step 8: Verify the new top-level CLI surface**

Run: `apmt -h`
Expected: the subcommand list now shows exactly `{kube}` (no longer `{shell,server_logs,app_logs,pods,dj}`).

- [ ] **Step 9: Verify the `kube` subgroup surface matches Task 2's baseline**

Run:

```bash
apmt kube -h
apmt kube shell -h
apmt kube server_logs -h
apmt kube app_logs -h
apmt kube pods -h
apmt kube dj -h
```

Expected: `apmt kube -h` lists `{shell,server_logs,app_logs,pods,dj}`. Each of the five `-h` outputs matches the corresponding pre-refactor output recorded in Task 2, Step 3 (same positional names, same `-f/--log-file` default on `app_logs`, same optional `app_label` on `pods`, same `nargs="*"` behavior on `dj`).

- [ ] **Step 10: Confirm the old top-level commands are gone**

Run: `apmt shell --help` (expect failure)
Expected: argparse error: `invalid choice: 'shell'`. This is the intended breaking change from Q3/spec decision.

- [ ] **Step 11: Commit**

Run:

```bash
git add apmt_cli/
git status   # sanity-check: 3 renames, 2 new files, 1 modified file
git commit -m "$(cat <<'EOF'
refactor: move kube commands into kube subpackage

Existing kubectl-wrapping commands move from the top level to
`apmt kube <command>` via a new `apmt_cli/kube/` subpackage. The root
`cli.py` is now group-agnostic: it only builds the root parser and calls
`kube.register(subparsers)`. Future non-kube groups will plug in the same
way.

Breaking change: `apmt shell` etc. are replaced by `apmt kube shell` etc.
No backward-compatibility aliases.
EOF
)"
```

Expected: single commit containing the three renames, `kube/__init__.py`, `kube/parser.py`, and the rewritten `cli.py`.

---

## Task 4: Fix stale pod-label selector docstrings

Three docstrings describe the label selector as `app=<app_label>-<namespace>-<namespace>` (with the namespace duplicated). The code actually builds `app=<app_label>-<namespace>` (single namespace). The docstring was wrong before this refactor; fix it now while the files are being touched.

**Files:**

- Modify: `apmt_cli/kube/commands.py:13`
- Modify: `apmt_cli/kube/commands.py:24`
- Modify: `apmt_cli/kube/utils.py:45`

- [ ] **Step 1: Confirm the three stale occurrences**

Run: `grep -n 'namespace>-<namespace' apmt_cli/kube/*.py`
Expected output:

```
apmt_cli/kube/commands.py:13:    format `app=<app_label>-<namespace>-<namespace>` to filter the results.
apmt_cli/kube/commands.py:24:            `app=<app_label>-<namespace>-<namespace>`. Defaults to None.
apmt_cli/kube/utils.py:45:    as `app=<app_label>-<namespace>-<namespace>`.
```

If you see more or fewer than three matches, stop and investigate — the file contents have drifted from the spec's assumption.

- [ ] **Step 2: Fix `apmt_cli/kube/commands.py` line 13**

Replace the stale text:

```
    format `app=<app_label>-<namespace>-<namespace>` to filter the results.
```

with:

```
    format `app=<app_label>-<namespace>` to filter the results.
```

- [ ] **Step 3: Fix `apmt_cli/kube/commands.py` line 24**

Replace:

```
            `app=<app_label>-<namespace>-<namespace>`. Defaults to None.
```

with:

```
            `app=<app_label>-<namespace>`. Defaults to None.
```

- [ ] **Step 4: Fix `apmt_cli/kube/utils.py` line 45**

Replace:

```
    as `app=<app_label>-<namespace>-<namespace>`.
```

with:

```
    as `app=<app_label>-<namespace>`.
```

- [ ] **Step 5: Verify all three occurrences are gone**

Run: `grep -n 'namespace>-<namespace' apmt_cli/kube/*.py`
Expected: no output. Exit code 1 (ripgrep / grep convention for "no matches") is the success signal here.

- [ ] **Step 6: Verify the new correct phrasing is present three times**

Run: `grep -cn 'app=<app_label>-<namespace>`' apmt_cli/kube/commands.py apmt_cli/kube/utils.py 2>/dev/null || grep -n 'app=<app_label>-<namespace>' apmt_cli/kube/*.py`
Expected: three matches total (two in `commands.py`, one in `utils.py`).

- [ ] **Step 7: Confirm nothing else in the files changed**

Run: `git diff --stat apmt_cli/kube/commands.py apmt_cli/kube/utils.py`
Expected: only comment/docstring lines changed; no code changes. Total churn is three lines.

- [ ] **Step 8: Commit**

```bash
git add apmt_cli/kube/commands.py apmt_cli/kube/utils.py
git commit -m "docs: fix stale pod-label selector docstrings

Three docstrings described the selector as app=<label>-<ns>-<ns> (ns
duplicated), but the code constructs app=<label>-<ns>. Correct the
docstrings to match the code."
```

---

## Task 5: Update README.md and CLAUDE.md

Two doc files reference the old command paths. Bring them in sync with the `apmt kube …` surface.

**Files:**

- Modify: `README.md`
- Modify: `CLAUDE.md` (if it is tracked — see Task 1's outcome; if still untracked and the user chose to leave it that way, skip the CLAUDE.md steps and tell the user to update it manually)

### README.md

Current usage block (in `README.md`, under `## Usage`):

```
apmt -h

apmt shell <app_name> <namespace>
apmt app_logs <app_name> <namespace>
```

Two problems: (1) the command prefix is wrong after the refactor, and (2) the argument order is wrong — the actual code takes `namespace` first, `app_label` second. Fix both.

- [ ] **Step 1: Replace the usage block**

In `README.md`, replace:

```
apmt -h

apmt shell <app_name> <namespace>
apmt app_logs <app_name> <namespace>
```

with:

```
apmt -h
apmt kube -h

apmt kube shell <namespace> <app_name>
apmt kube app_logs <namespace> <app_name>
```

- [ ] **Step 2: Verify `README.md` no longer references `apmt shell` or `apmt app_logs` at the top level**

Run: `grep -nE 'apmt (shell|server_logs|app_logs|pods|dj) ' README.md`
Expected: no output. All references to the old top-level commands are gone.

### CLAUDE.md

Only run the following steps if `CLAUDE.md` is tracked in git after Task 1. Otherwise update it manually and skip these steps.

- [ ] **Step 3: Update the Architecture section's module paths**

In the Architecture bullet list, the current paths (`apmt_cli/cli.py`, `apmt_cli/commands.py`, `apmt_cli/utils.py`, `apmt_cli/completion.py`) need to be updated to:

- `apmt_cli/cli.py` — now described as **group-agnostic root**: builds the root parser and calls each group's `register(subparsers)`. No group-specific imports.
- `apmt_cli/kube/parser.py` — exposes `register(subparsers)`; builds the `kube` subparser and its five subcommands.
- `apmt_cli/kube/commands.py` — handlers (moved from top level).
- `apmt_cli/kube/utils.py` — kubectl query helpers (moved from top level).
- `apmt_cli/kube/completion.py` — argcomplete completers (moved from top level).

Rewrite the bullet list to reflect the above. Keep the existing prose about `set_defaults(func=…)` dispatch, the kubectl query helpers being the right place for new kubectl code, and the `-it` TTY subprocess pattern — all of that still applies, just scoped to `kube/`.

- [ ] **Step 4: Update the "pod-label convention" section**

Change the file path references from `commands.list_pods` / `utils.get_pods_metadata` to `kube.commands.list_pods` / `kube.utils.get_pods_metadata`. Delete the paragraph warning about the stale docstring (the docstring was fixed in Task 4).

- [ ] **Step 5: Add a short "Adding a new command group" subsection**

Append this subsection under Architecture:

````markdown
### Adding a new command group

A group is a subpackage under `apmt_cli/` that exposes one public function: `register(subparsers)`. To add one (e.g. `git`):

1. Create `apmt_cli/git/` with `__init__.py`, `parser.py`, and whatever of `commands.py`, `utils.py`, `completion.py` the group needs.
2. `parser.py` defines `register(subparsers)` that calls `subparsers.add_parser("git", …)` and attaches subcommands.
3. `__init__.py` re-exports `register` (`from .parser import register`).
4. In `apmt_cli/cli.py`, add `from . import git` and `git.register(subparsers)` beside the existing `kube.register(subparsers)` call.

Do not add helpers at the top-level `apmt_cli/` package. Each group stays self-contained. Only extract shared infrastructure when a concrete second-group use case duplicates the pattern — not speculatively.
````

- [ ] **Step 6: Commit**

```bash
git add README.md CLAUDE.md  # omit CLAUDE.md if it is still untracked
git commit -m "docs: update README and CLAUDE.md for kube subgroup"
```

---

## Task 6: Final end-to-end verification

Confirm the restructured CLI behaves as expected before declaring done.

- [ ] **Step 1: Reinstall to pick up the new package layout**

Run: `pip install -e .`
Expected: no errors. The entry point `apmt` still resolves to `apmt_cli.cli:run`.

- [ ] **Step 2: Smoke-test the top-level and kube-level help**

Run:

```bash
apmt -h
apmt kube -h
```

Expected: `apmt -h` shows only `{kube}`. `apmt kube -h` shows `{shell,server_logs,app_logs,pods,dj}`. No stack traces.

- [ ] **Step 3: Smoke-test an actual kube command that does NOT touch the cluster**

The simplest way to exercise arg parsing without a live cluster is to trigger argparse validation:

```bash
apmt kube shell   # expect: error: required: namespace, app_label
apmt kube pods    # expect: error: required: namespace
```

Expected: argparse prints a usage line and exits non-zero complaining about missing positionals. No Python traceback.

- [ ] **Step 4: Verify argcomplete still registers**

Run: `register-python-argcomplete apmt | head -5`
Expected: prints bash completion script header (no traceback, no "not marked" error). If this errors with a message about the script not being marked with `PYTHON_ARGCOMPLETE_OK`, re-check that the first line of `apmt_cli/cli.py` is literally `# PYTHON_ARGCOMPLETE_OK`.

- [ ] **Step 5: Optional live check (only if a real cluster is configured)**

If the user has kubectl configured against a real namespace, run:

```bash
apmt kube pods <some-namespace>
```

Expected: pod list is printed (same output as pre-refactor `apmt pods <some-namespace>` would have given). Skip this step if no cluster is available — the earlier steps are sufficient to confirm the refactor is correct.

- [ ] **Step 6: Report completion**

Run: `git log --oneline -n 5`
Expected to show, from newest to oldest: `docs: update README and CLAUDE.md…`, `docs: fix stale pod-label selector docstrings`, `refactor: move kube commands into kube subpackage`, plus whatever landed in Task 1 and the spec commit.

Report to the user: "Restructure complete. `apmt kube …` is the new command surface; `apmt -h` and `apmt kube -h` verified. Three commits on `main`."

---

## Self-Review (performed at plan-write time)

**Spec coverage check:**

- Target package layout (spec §Design/Target layout) → Task 3 creates it.
- Group contract `register(subparsers)` (spec §Group contract) → Task 3 Step 4/5/6 implement it verbatim.
- Root `cli.py` stays group-agnostic (spec §Properties) → Task 3 Step 6 rewrites `cli.py` with zero kube-specific imports beyond `from . import kube`.
- `PYTHON_ARGCOMPLETE_OK` preserved on `cli.py` (spec §Properties) → Task 3 Step 6 keeps it as line 1; Task 6 Step 4 verifies argcomplete still fires.
- Cross-group conventions (exit codes, stdio, no hidden state, completer isolation) → these are properties of existing code that this refactor preserves. No code change required.
- Deferred items (shared subprocess wrapper, base class, logging, config) → none introduced. Plan explicitly says "do not add these" in the preamble.
- Migration plan steps 1–6 (spec §Migration plan) → map to Tasks 3, 3, 3, 4, 5, 6 respectively. All covered.
- Breaking change acknowledgment (spec §Scope boundary) → Task 3 Step 10 verifies the old top-level commands are gone; commit message calls it out.

**Placeholder scan:** No "TBD", "TODO", "implement later", or "similar to Task N" strings in the plan. Every code block is complete and self-contained.

**Type/name consistency:** `register(subparsers)` signature is identical across `__init__.py`, `parser.py`, and `cli.py`. Command names (`shell`, `server_logs`, `app_logs`, `pods`, `dj`) match the pre-refactor ones exactly. Handler imports in `parser.py` (`django_command`, `exec_shell`, `list_pods`, `stream_app_logs`, `stream_server_logs`) match the actual function names in `commands.py`. Completer imports (`app_label_completer`, `namespace_completer`) match the actual names in `completion.py`.

No issues found.
