# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

`apmt-cli` is a small Python CLI that wraps `kubectl` to make working with ApnaMart microservice pods (shell, logs, Django management commands, pod listing) ergonomic. It is a thin convenience layer — all real work is delegated to `kubectl` via `subprocess`.

## Install / Run

```bash
pip install -e .          # editable install while developing
apmt -h                   # entry point (defined in pyproject.toml → apmt_cli.cli:run)
```

There is no test suite, linter config, or CI in this repo. Runtime deps: `argcomplete` only. Targets Python 3.8+.

Shell tab completion is powered by `argcomplete` and requires activation (e.g. `eval "$(register-python-argcomplete apmt)"`) — the `# PYTHON_ARGCOMPLETE_OK` marker at the top of `cli.py` must be preserved.

## Architecture

Four modules, each with a narrow responsibility — keep changes scoped to the right layer:

- `apmt_cli/cli.py` — argparse wiring only. Defines subcommands (`shell`, `server_logs`, `app_logs`, `pods`, `dj`) via a shared `parent_parser` that provides the `namespace` + `app_label` positional args. Attaches argcomplete completers to those args. Each subcommand's `set_defaults(func=...)` dispatches to a handler in `commands.py`.
- `apmt_cli/commands.py` — user-facing command handlers. Each function builds a `kubectl` argv list and runs it via `subprocess.run(..., check=True)` (or `check_output` when parsing). On `CalledProcessError` they print to stderr and `sys.exit(1)`; `exec_shell` additionally treats exit code 130 as a clean Ctrl+C and falls back from `/bin/bash` to `/bin/sh`.
- `apmt_cli/utils.py` — kubectl query helpers: `get_all_namespaces`, `get_pods_metadata` (returns parsed JSON), `get_pod_name_from_app_label`, `get_app_labels`. All kubectl invocations flow through here — add new query helpers here rather than inlining `kubectl` calls in `commands.py`.
- `apmt_cli/completion.py` — argcomplete callbacks that delegate to the utils helpers. `app_label_completer` depends on `parsed_args.namespace` being set first, which is why `namespace` is the first positional in the shared parent parser.

### The pod-label convention (important)

Pods are filtered by the label selector `app=<app_label>-<namespace>` — see `commands.list_pods` and `utils.get_pods_metadata`. The reverse parse in `utils.get_app_labels` uses `app_label.split(namespace)[0][:-1]` to strip the trailing `-<namespace>` suffix, which assumes the namespace substring does not also appear earlier in the label. If you change the label format in one place, update both the forward construction (`f"{app_label}-{namespace}"`) and the reverse parse.

Some docstrings incorrectly describe the selector as `<app_label>-<namespace>-<namespace>` (duplicated) — the code is the source of truth; the docstring is stale.

### Interactive vs. streaming subprocess calls

`exec_shell`, `django_command`, and `stream_app_logs` use `kubectl exec -it ... -- /bin/bash -c "..."` to attach a TTY; `stream_server_logs` uses `kubectl logs -f`. None of these capture output — they inherit the parent stdio so the user sees live terminal output. Don't switch them to `check_output` or add piping unless you are intentionally changing that UX.
