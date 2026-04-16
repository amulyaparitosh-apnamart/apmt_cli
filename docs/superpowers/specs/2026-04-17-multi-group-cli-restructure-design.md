# Multi-group CLI Restructure

**Date:** 2026-04-17
**Status:** Approved for implementation planning

## Problem

`apmt-cli` today is a single-purpose wrapper around `kubectl`: five top-level commands (`shell`, `server_logs`, `app_logs`, `pods`, `dj`) all dispatch into kubectl via `subprocess`. The layout reflects that singular purpose — `apmt_cli/commands.py`, `apmt_cli/utils.py`, `apmt_cli/completion.py` all implicitly mean "kube."

We want to extend the CLI with command groups that are **not** kubectl-related (a mix: other CLI wrappers, HTTP API calls, local dev utilities, DB tasks). The current layout has no room to do that cleanly — adding a non-kube group would either pollute the top-level `commands.py`/`utils.py` files or require ad-hoc namespacing at the file level. Both break down once a second group exists.

## Goals

- A package structure where each command group owns its own parser, handlers, helpers, and completers — with no cross-group leakage.
- Root CLI module (`cli.py`) contains zero group-specific knowledge. Adding a new group is one subpackage plus one line in `cli.py`.
- Preserve all existing kube functionality and behavior.
- Keep the tool stateless — no config files, no runtime state.

## Non-goals

- No new command groups in this change. Only the kube restructure lands; future groups are separate follow-ups.
- No shared helper modules (`apmt_cli/shared/...`) introduced speculatively. Extract when a second group actually duplicates a pattern.
- No plugin / entry-point discovery system. Scope is ≤5 groups owned by one team; central registration is the right fit.
- No base class, protocol, or decorator for groups. A plain `register(subparsers)` function is the contract.
- No test suite, logging module, or config loader added.

## Scope boundary: this is a breaking change

Existing commands move from top level (`apmt shell …`) to under a `kube` subgroup (`apmt kube shell …`). No backward-compat shims or aliases. Users and any shell scripts must update invocations. README update communicates the change.

## Design

### Target package layout

```
apmt_cli/
  __init__.py
  cli.py                 # root argparse parser; wires up groups
  kube/
    __init__.py          # re-exports `register`
    parser.py            # register(subparsers) -> builds the `kube` subparser tree
    commands.py          # handlers (moved from apmt_cli/commands.py)
    utils.py             # kubectl query helpers (moved from apmt_cli/utils.py)
    completion.py        # argcomplete completers (moved from apmt_cli/completion.py)
```

Future groups (`git/`, `api/`, `db/`, …) follow the same shape. The root package contains only `cli.py` and group subpackages — no top-level `commands.py`, `utils.py`, or `completion.py`.

### Group contract

Every group subpackage exposes exactly one public callable:

```python
# apmt_cli/kube/__init__.py
from .parser import register

__all__ = ["register"]
```

```python
# apmt_cli/kube/parser.py
def register(subparsers) -> None:
    """Attach the `kube` subparser (and its subcommands) to the root parser."""
    kube = subparsers.add_parser("kube", help="Kubernetes pod operations")
    kube_sub = kube.add_subparsers(dest="kube_command", required=True)

    pod_parent = argparse.ArgumentParser(add_help=False)
    pod_parent.add_argument("namespace", ...).completer = namespace_completer
    pod_parent.add_argument("app_label", ...).completer = app_label_completer

    shell = kube_sub.add_parser("shell", parents=[pod_parent], help="Open shell in pod")
    shell.set_defaults(func=lambda a: exec_shell(a.namespace, a.app_label))
    # ... remaining subcommands identical in behavior to today
```

```python
# apmt_cli/cli.py
# PYTHON_ARGCOMPLETE_OK
import argparse, sys, argcomplete
from . import kube  # future: from . import git, api, ...

def make_parser():
    parser = argparse.ArgumentParser(description="apmt CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)
    kube.register(subparsers)
    # future-group.register(subparsers)  ← one line per group
    argcomplete.autocomplete(parser)
    return parser

def run():
    try:
        args = make_parser().parse_args()
        args.func(args)
    except KeyboardInterrupt:
        print("\nOperation cancelled by user.", file=sys.stderr)
        sys.exit(0)
```

### Properties this contract gives us

- **Root module stays oblivious.** `cli.py` never imports from inside a group (handlers, completers, utils) — only the group's `register`.
- **`func` dispatch is preserved** exactly as today (`set_defaults(func=…)`), so `run()` doesn't grow a dispatch switch.
- **Completers live with their group.** No shared completion module everyone edits.
- **`PYTHON_ARGCOMPLETE_OK` stays on `cli.py`** — the marker belongs on the entry-point module.
- **Easy to upgrade the contract later.** If we ever need richer registration (context objects, lifecycle hooks), promoting `register` to a `typing.Protocol` is a localized refactor.

### Cross-group conventions

Applied socially (no base class enforcing them):

1. **Exit codes.** Handlers return on success. On expected failure (remote tool failed, resource not found, bad input), print to `sys.stderr` and `sys.exit(1)`. Ctrl+C propagates as `KeyboardInterrupt` for the root `run()` to handle.
2. **Stdio discipline.** Interactive/streaming commands inherit the parent stdio (no capture). Query helpers use `subprocess.check_output` and return parsed data. Matches the current kube split.
3. **No hidden state.** Handler behavior is a pure function of argv and environment. No module-level mutable singletons, no lazy-loaded config objects.
4. **Completer isolation.** A completer reads only from `parsed_args` and the outside world — never from another group.

### Deferred on purpose (YAGNI)

The following are intentionally **not** introduced now. Each has a concrete trigger for revisiting:

| Item | Trigger to add |
|---|---|
| `apmt_cli/shared/subprocess.py` wrapper for the `run → stderr → exit(1)` pattern | A second group actually duplicates the pattern |
| `Group` base class / `@register_group` decorator | The `register(subparsers)` signature proves insufficient for a real group |
| Logging module | Someone requests structured logs |
| Config loader (file or env-driven) | A command genuinely needs persistent config — still not planned per Q4 decision |

## Migration plan

One focused PR. No behavior changes, no new features — just the move.

1. **Create `kube/` subpackage.** Move files with `git mv` to preserve history:
   - `apmt_cli/commands.py` → `apmt_cli/kube/commands.py`
   - `apmt_cli/utils.py` → `apmt_cli/kube/utils.py`
   - `apmt_cli/completion.py` → `apmt_cli/kube/completion.py`
   - Add `apmt_cli/kube/__init__.py` re-exporting `register`.
2. **Extract kube parser wiring** into `apmt_cli/kube/parser.py`. Lift the five `subparsers.add_parser(...)` blocks out of today's `cli.py` into a `register(subparsers)` function. The top-level subparser becomes `kube`; the five existing commands become its subcommands. Convert imports to relative (`from .commands import …`).
3. **Shrink `apmt_cli/cli.py`** to: root parser, `kube.register(subparsers)`, `argcomplete.autocomplete`, and the existing `run()` / `KeyboardInterrupt` handling. Keep `# PYTHON_ARGCOMPLETE_OK`.
4. **Fix stale docstrings** touched during the move. Several docstrings in `commands.py` and `utils.py` describe the label selector as `app=<app_label>-<namespace>-<namespace>`; the code actually uses `app=<app_label>-<namespace>`. Correct docstrings to match code.
5. **Update `README.md`** usage examples (`apmt shell` → `apmt kube shell`, etc.) and **update `CLAUDE.md`** sections on architecture and the pod-label convention to reflect the new paths.
6. **Manual smoke test.** Reinstall (`pip install -e .`) and exercise each command against a real namespace. Verify argcomplete still triggers (`eval "$(register-python-argcomplete apmt)"`).

### Explicitly out of scope for this PR

- Any new command groups.
- Any extracted shared helper module.
- Any test suite.
- Any behavior change beyond the command path rename.

## Open questions

None at design time. Implementation plan will surface any concrete ones.
