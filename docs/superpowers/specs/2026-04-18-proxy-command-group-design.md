# Proxy Command Group Design

## Purpose

Add an `apmt proxy` command group that streamlines Android HTTP traffic capture using ADB and mitmproxy. The unified `run` command sets up ADB port forwarding, configures the device proxy, launches `mitmweb`, and auto-cleans up on exit.

## Commands

| Command | What it does |
|---|---|
| `apmt proxy run [--port N]` | ADB reverse + set proxy + launch `mitmweb`. On Ctrl+C, auto-resets proxy and removes ADB reverse. Default port 8080. |
| `apmt proxy start [--port N]` | ADB reverse + set proxy. No mitmweb launch. |
| `apmt proxy stop [--port N]` | Reset proxy + remove ADB reverse. Safety net for unclean exits. |
| `apmt proxy reset` | Just reset proxy (`adb shell settings put global http_proxy :0`). |

### Shared `--port` flag

Default: `8080`. Used by `run`, `start`, and `stop`. Not used by `reset` (reset is port-independent).

## ADB Commands

```shell
# Port forwarding (mobile -> PC)
adb reverse tcp:PORT tcp:PORT

# Set mobile proxy
adb shell settings put global http_proxy 127.0.0.1:PORT

# Remove port forwarding
adb reverse --remove tcp:PORT

# Reset proxy
adb shell settings put global http_proxy :0
```

## Architecture

```
apmt_cli/proxy/
├── __init__.py      # re-exports register from parser
├── parser.py        # register(subparsers) — defines run, start, stop, reset + --port flag
└── commands.py      # command handlers: run_proxy, start_proxy, stop_proxy, reset_proxy
```

No `utils.py` or `completion.py` needed. ADB calls are simple enough to inline in `commands.py`.

### Registration

`cli.py` gets one new import (`from . import proxy`) and one new call (`proxy.register(subparsers)`).

## `run` Command Flow

1. Run `adb reverse tcp:PORT tcp:PORT`
2. Run `adb shell settings put global http_proxy 127.0.0.1:PORT`
3. Run `mitmweb --listen-port PORT` via `subprocess.run`
4. When subprocess ends (Ctrl+C / normal exit), execute cleanup: reset proxy + remove ADB reverse (same logic as `stop`)
5. Cleanup is wrapped in `try/finally` so it runs even on exceptions

### Why `mitmweb` for the unified command

`mitmweb` is a non-blocking browser UI (HTTP server) that shuts down cleanly on SIGINT. This makes auto-cleanup on Ctrl+C safe and reliable, unlike `mitmproxy`'s TUI which has its own complex signal handling. For standalone TUI usage, users can run `mitmproxy` directly — no wrapper needed.

## Error Handling

- If `adb` or `mitmweb` is not found / fails to execute: print to stderr and `sys.exit(1)` (same pattern as `kube` commands).
- If ADB reverse or set-proxy fails during `run`: exit early, do not launch `mitmweb`.
- Cleanup in `run` is best-effort: if reset fails, print a warning to stderr but do not crash.

## Design Decisions

- **No `mitmproxy` / `mitmweb` standalone subcommands:** Users can run these directly from their shell; wrapping them adds no value.
- **No `adb-reverse` / `set-proxy` individual subcommands:** `start` covers both, and running them individually is rare enough to just use `adb` directly.
- **`reset` is separate from `stop`:** `reset` only clears the proxy setting (port-independent). `stop` does both reset and removes the ADB reverse for a given port.
- **`run` always uses `mitmweb`:** Ensures safe auto-cleanup. TUI users can use `mitmproxy` directly alongside `apmt proxy start` / `apmt proxy stop`.
