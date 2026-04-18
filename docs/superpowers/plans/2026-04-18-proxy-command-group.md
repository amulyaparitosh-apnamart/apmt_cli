# Proxy Command Group Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `apmt proxy` command group for Android HTTP traffic capture via ADB + mitmproxy.

**Architecture:** New `apmt_cli/proxy/` subpackage following the existing pattern (`__init__.py`, `parser.py`, `commands.py`). Four subcommands: `run`, `start`, `stop`, `reset`. The `run` command uses `try/finally` for auto-cleanup.

**Tech Stack:** Python 3.8+, subprocess, argparse, adb, mitmweb

---

### Task 1: Create `apmt_cli/proxy/commands.py`

**Files:**
- Create: `apmt_cli/proxy/commands.py`

- [ ] **Step 1: Create the commands module with all four handlers**

```python
from __future__ import annotations

import subprocess
import sys

DEFAULT_PORT = 8080


def _adb_reverse(port: int) -> None:
    """Set up ADB reverse port forwarding."""
    subprocess.run(
        ["adb", "reverse", f"tcp:{port}", f"tcp:{port}"],
        check=True,
    )


def _set_proxy(port: int) -> None:
    """Configure the Android device's HTTP proxy."""
    subprocess.run(
        ["adb", "shell", "settings", "put", "global", "http_proxy", f"127.0.0.1:{port}"],
        check=True,
    )


def _reset_proxy() -> None:
    """Reset the Android device's HTTP proxy to default."""
    subprocess.run(
        ["adb", "shell", "settings", "put", "global", "http_proxy", ":0"],
        check=True,
    )


def _remove_reverse(port: int) -> None:
    """Remove ADB reverse port forwarding."""
    subprocess.run(
        ["adb", "reverse", "--remove", f"tcp:{port}"],
        check=True,
    )


def run_proxy(args) -> None:
    """ADB reverse + set proxy + launch mitmweb. Auto-cleans up on exit."""
    port = args.port

    try:
        _adb_reverse(port)
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to set up ADB reverse. Is adb installed and device connected?", file=sys.stderr)
        sys.exit(1)

    try:
        _set_proxy(port)
    except subprocess.CalledProcessError:
        print("Error: Failed to set device proxy.", file=sys.stderr)
        sys.exit(1)

    print(f"Proxy configured on device (127.0.0.1:{port})")
    print("Launching mitmweb... Press Ctrl+C to stop.\n")

    try:
        subprocess.run(["mitmweb", "--listen-port", str(port)], check=True)
    except FileNotFoundError:
        print("Error: mitmweb not found. Is mitmproxy installed?", file=sys.stderr)
        sys.exit(1)
    except (subprocess.CalledProcessError, KeyboardInterrupt):
        pass
    finally:
        print("\nCleaning up...")
        try:
            _reset_proxy()
            _remove_reverse(port)
            print("Proxy reset and ADB reverse removed.")
        except (FileNotFoundError, subprocess.CalledProcessError):
            print("Warning: Cleanup failed. Run 'apmt proxy stop' manually.", file=sys.stderr)


def start_proxy(args) -> None:
    """Set up ADB reverse and device proxy without launching mitmweb."""
    port = args.port

    try:
        _adb_reverse(port)
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to set up ADB reverse. Is adb installed and device connected?", file=sys.stderr)
        sys.exit(1)

    try:
        _set_proxy(port)
    except subprocess.CalledProcessError:
        print("Error: Failed to set device proxy.", file=sys.stderr)
        sys.exit(1)

    print(f"Proxy configured on device (127.0.0.1:{port})")


def stop_proxy(args) -> None:
    """Reset proxy and remove ADB reverse."""
    port = args.port

    try:
        _reset_proxy()
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to reset device proxy.", file=sys.stderr)
        sys.exit(1)

    try:
        _remove_reverse(port)
    except subprocess.CalledProcessError:
        print("Error: Failed to remove ADB reverse.", file=sys.stderr)
        sys.exit(1)

    print("Proxy reset and ADB reverse removed.")


def reset_proxy(args) -> None:
    """Reset only the device's HTTP proxy setting."""
    try:
        _reset_proxy()
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to reset device proxy. Is adb installed and device connected?", file=sys.stderr)
        sys.exit(1)

    print("Device proxy reset.")
```

- [ ] **Step 2: Commit**

```bash
git add apmt_cli/proxy/commands.py
git commit -m "feat(proxy): add command handlers for proxy group"
```

---

### Task 2: Create `apmt_cli/proxy/parser.py`

**Files:**
- Create: `apmt_cli/proxy/parser.py`

- [ ] **Step 1: Create the parser module**

```python
from __future__ import annotations

from .commands import DEFAULT_PORT, reset_proxy, run_proxy, start_proxy, stop_proxy


def register(subparsers) -> None:
    """Attach the `proxy` subparser (and its subcommands) to the root parser."""
    proxy_parser = subparsers.add_parser(
        "proxy", help="Android HTTP proxy tools (ADB + mitmproxy)"
    )
    proxy_sub = proxy_parser.add_subparsers(dest="proxy_command", required=True)

    # run
    run_p = proxy_sub.add_parser(
        "run",
        help="Set up ADB proxy and launch mitmweb (auto-cleanup on exit)",
    )
    run_p.add_argument(
        "--port", type=int, default=DEFAULT_PORT,
        help=f"Proxy port (default: {DEFAULT_PORT})",
    )
    run_p.set_defaults(func=run_proxy)

    # start
    start_p = proxy_sub.add_parser(
        "start", help="Set up ADB reverse and device proxy"
    )
    start_p.add_argument(
        "--port", type=int, default=DEFAULT_PORT,
        help=f"Proxy port (default: {DEFAULT_PORT})",
    )
    start_p.set_defaults(func=start_proxy)

    # stop
    stop_p = proxy_sub.add_parser(
        "stop", help="Reset proxy and remove ADB reverse"
    )
    stop_p.add_argument(
        "--port", type=int, default=DEFAULT_PORT,
        help=f"Proxy port (default: {DEFAULT_PORT})",
    )
    stop_p.set_defaults(func=stop_proxy)

    # reset
    reset_p = proxy_sub.add_parser(
        "reset", help="Reset device HTTP proxy setting"
    )
    reset_p.set_defaults(func=reset_proxy)
```

- [ ] **Step 2: Commit**

```bash
git add apmt_cli/proxy/parser.py
git commit -m "feat(proxy): add argument parser with run/start/stop/reset subcommands"
```

---

### Task 3: Create `apmt_cli/proxy/__init__.py` and register in CLI

**Files:**
- Create: `apmt_cli/proxy/__init__.py`
- Modify: `apmt_cli/cli.py:7` (add import)
- Modify: `apmt_cli/cli.py:15-17` (add registration)

- [ ] **Step 1: Create the `__init__.py`**

```python
from .parser import register

__all__ = ["register"]
```

- [ ] **Step 2: Update `cli.py` to import and register the proxy group**

In `apmt_cli/cli.py`, change line 7:

```python
# Before:
from . import db, kube, project

# After:
from . import db, kube, project, proxy
```

Add `proxy.register(subparsers)` after line 17:

```python
# Before:
    db.register(subparsers)
    kube.register(subparsers)
    project.register(subparsers)

# After:
    db.register(subparsers)
    kube.register(subparsers)
    project.register(subparsers)
    proxy.register(subparsers)
```

- [ ] **Step 3: Verify the CLI loads**

Run: `apmt proxy -h`

Expected output showing `run`, `start`, `stop`, `reset` subcommands.

- [ ] **Step 4: Verify each subcommand's help**

Run: `apmt proxy run -h`

Expected: shows `--port` flag with default 8080.

Run: `apmt proxy reset -h`

Expected: no `--port` flag.

- [ ] **Step 5: Commit**

```bash
git add apmt_cli/proxy/__init__.py apmt_cli/cli.py
git commit -m "feat(proxy): register proxy command group in CLI"
```

---

### Task 4: Update CLAUDE.md

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Add proxy group to the Architecture section**

After the `project/manifest.py` bullet in the Architecture section, add:

```markdown
- `apmt_cli/proxy/parser.py` — Exposes `register(subparsers)` that attaches the `proxy` subparser and its four subcommands (`run`, `start`, `stop`, `reset`). `run`, `start`, and `stop` accept a `--port` flag (default 8080). Each subcommand's `set_defaults(func=...)` dispatches to a handler in `commands.py`.
- `apmt_cli/proxy/commands.py` — Command handlers for Android proxy workflows. `run_proxy` sets up ADB reverse + proxy, launches `mitmweb`, and auto-cleans up via `try/finally`. `start_proxy` and `stop_proxy` handle manual setup/teardown. `reset_proxy` clears just the device HTTP proxy. All ADB/mitmweb invocations use `subprocess.run` with `check=True`; errors print to stderr and `sys.exit(1)`.
```

- [ ] **Step 2: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: add proxy group to CLAUDE.md architecture section"
```
