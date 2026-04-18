# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

`apmt-cli` is a Python CLI for ApnaMart development workflows. Currently has two command groups: `kube` (kubectl wrapper for pod operations) and `project` (feature workspace management using git worktrees).

## Install / Run

```bash
pip install -e .          # editable install while developing
apmt -h                   # entry point (defined in pyproject.toml → apmt_cli.cli:run)
```

There is no test suite, linter config, or CI in this repo. Runtime deps: `argcomplete`, `questionary`. Targets Python 3.8+.

Shell tab completion is powered by `argcomplete` and requires activation (e.g. `eval "$(register-python-argcomplete apmt)"`) — the `# PYTHON_ARGCOMPLETE_OK` marker at the top of `cli.py` must be preserved.

## Architecture

Two command groups (`kube/`, `project/`), each a self-contained subpackage. Keep changes scoped to the right layer:

- `apmt_cli/cli.py` — Group-agnostic root entry point. Builds the root parser, calls each group's `register(subparsers)`, and handles `KeyboardInterrupt`. Contains zero group-specific imports beyond `from . import kube` and `from . import project`.
- `apmt_cli/kube/parser.py` — Exposes `register(subparsers)` that attaches the `kube` subparser and its five subcommands (`shell`, `server_logs`, `app_logs`, `pods`, `dj`). Uses a shared `pod_parent` parent parser for the common `(namespace, app_label)` positional args. Each subcommand's `set_defaults(func=...)` dispatches to a handler in `commands.py`.
- `apmt_cli/kube/commands.py` — User-facing command handlers (moved from top level). Each function builds a `kubectl` argv and runs it via `subprocess`. On `CalledProcessError` they print to stderr and `sys.exit(1)`; `exec_shell` treats exit code 130 as clean Ctrl+C and falls back from `/bin/bash` to `/bin/sh`.
- `apmt_cli/kube/utils.py` — kubectl query helpers: `get_all_namespaces`, `get_pods_metadata`, `get_pod_name_from_app_label`, `get_app_labels`. All kubectl query invocations flow through here.
- `apmt_cli/kube/completion.py` — argcomplete callbacks that delegate to the utils helpers. `app_label_completer` depends on `parsed_args.namespace` being set first.
- `apmt_cli/project/parser.py` — Exposes `register(subparsers)` that attaches the `project` subparser and its eight subcommands (`create`, `list`, `status`, `info`, `add-repo`, `remove-repo`, `destroy`, `open`). No argcomplete completers — all inputs are interactive (questionary) or filesystem-derived.
- `apmt_cli/project/commands.py` — Command handlers. Read-only: `list_projects`, `project_status`, `project_info`, `open_project`. Mutating: `create_project`, `add_repo`, `remove_repo`, `destroy_project`. Mutating commands run pre-flight validation before any git operations.
- `apmt_cli/project/utils.py` — Git helpers: repo discovery, pre-flight checks (`preflight_create`, `preflight_add_repo`, `preflight_remove_repo`, `preflight_destroy`), and worktree operations (`pull_main`, `create_worktree`, `remove_worktree`, `get_worktree_status`).
- `apmt_cli/project/manifest.py` — Constants (`REPOS_DIR`, `PROJECTS_DIR`), manifest read/write, and project detection (`find_project_root` walks up from cwd looking for `.apmt-project.json`).
- `apmt_cli/proxy/parser.py` — Exposes `register(subparsers)` that attaches the `proxy` subparser and its four subcommands (`run`, `start`, `stop`, `reset`). `run`, `start`, and `stop` accept a `--port` flag (default 8080). Each subcommand's `set_defaults(func=...)` dispatches to a handler in `commands.py`.
- `apmt_cli/proxy/commands.py` — Command handlers for Android proxy workflows. `run_proxy` sets up ADB reverse + proxy, launches `mitmweb`, and auto-cleans up via `try/finally`. `start_proxy` and `stop_proxy` handle manual setup/teardown. `reset_proxy` clears just the device HTTP proxy. All ADB/mitmweb invocations use `subprocess.run` with `check=True`; errors print to stderr and `sys.exit(1)`.

### The pod-label convention (important)

Pods are filtered by the label selector `app=<app_label>-<namespace>` — see `kube/commands.list_pods` and `kube/utils.get_pods_metadata`. The reverse parse in `kube/utils.get_app_labels` uses `app_label.split(namespace)[0][:-1]` to strip the trailing `-<namespace>` suffix, which assumes the namespace substring does not also appear earlier in the label. If you change the label format in one place, update both the forward construction (`f"{app_label}-{namespace}"`) and the reverse parse.

### Interactive vs. streaming subprocess calls

`kube/commands.exec_shell`, `kube/commands.django_command`, and `kube/commands.stream_app_logs` use `kubectl exec -it ... -- /bin/bash -c "..."` to attach a TTY; `kube/commands.stream_server_logs` uses `kubectl logs -f`. None of these capture output — they inherit the parent stdio so the user sees live terminal output. Don't switch them to `check_output` or add piping unless you are intentionally changing that UX.

### Adding a new command group

A group is a subpackage under `apmt_cli/` that exposes one public function: `register(subparsers)`. To add one (e.g. `git`):

1. Create `apmt_cli/git/` with `__init__.py`, `parser.py`, and whatever of `commands.py`, `utils.py`, `completion.py` the group needs.
2. `parser.py` defines `register(subparsers)` that calls `subparsers.add_parser("git", ...)` and attaches subcommands.
3. `__init__.py` re-exports `register` (`from .parser import register`).
4. In `apmt_cli/cli.py`, add `from . import git` and `git.register(subparsers)` beside the existing `kube.register(subparsers)` call.

Do not add helpers at the top-level `apmt_cli/` package. Each group stays self-contained. Only extract shared infrastructure when a second group actually duplicates a pattern.
