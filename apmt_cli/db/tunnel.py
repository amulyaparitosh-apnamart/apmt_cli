from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone

from .config import (
    CLUSTER_CONTEXT,
    LOCAL_PORT,
    PID_FILE,
    PGBOUNCER_NAMESPACE,
    PGBOUNCER_SERVICE,
    REMOTE_PORT,
)


def _format_uptime(seconds: int) -> str:
    """Format seconds into a human-readable uptime string."""
    if seconds < 60:
        return f"{seconds}s"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    if hours < 24:
        remaining_m = minutes % 60
        return f"{hours}h{remaining_m}m" if remaining_m else f"{hours}h"
    days = hours // 24
    remaining_h = hours % 24
    return f"{days}d{remaining_h}h" if remaining_h else f"{days}d"


def is_alive() -> bool:
    """Check if the tunnel process is still running."""
    if not os.path.exists(PID_FILE):
        return False
    try:
        with open(PID_FILE) as f:
            pid = int(f.read().strip())
        os.kill(pid, 0)
        return True
    except (ValueError, ProcessLookupError, PermissionError):
        # Stale PID file — clean up
        _cleanup_pid_file()
        return False


def start() -> dict:
    """Start the kubectl port-forward tunnel.

    Returns a dict with pid and port on success.
    Exits with code 1 on failure.
    If a tunnel is already running, returns its info without starting a new one.
    """
    if is_alive():
        info = status()
        print(
            f"Tunnel already running (PID {info['pid']}) on port {LOCAL_PORT}",
            file=sys.stderr,
        )
        return info

    command = [
        "kubectl",
        f"--context={CLUSTER_CONTEXT}",
        "-n",
        PGBOUNCER_NAMESPACE,
        "port-forward",
        PGBOUNCER_SERVICE,
        f"{LOCAL_PORT}:{REMOTE_PORT}",
    ]

    try:
        proc = subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        print("Error: kubectl not found. Is it installed and in PATH?", file=sys.stderr)
        sys.exit(1)

    time.sleep(2)

    if proc.poll() is not None:
        print(
            "Error: Failed to start tunnel. Check VPN and kubectl context.",
            file=sys.stderr,
        )
        sys.exit(1)

    with open(PID_FILE, "w") as f:
        f.write(str(proc.pid))

    print(f"Tunnel active on localhost:{LOCAL_PORT} (PID {proc.pid})")
    return {"pid": proc.pid, "port": LOCAL_PORT}


def stop() -> None:
    """Stop the tunnel and clean up the PID file."""
    if not os.path.exists(PID_FILE):
        print("No tunnel running")
        return

    try:
        with open(PID_FILE) as f:
            pid = int(f.read().strip())
    except (ValueError, FileNotFoundError):
        _cleanup_pid_file()
        print("No tunnel running")
        return

    try:
        os.kill(pid, signal.SIGTERM)
        print(f"Tunnel stopped (PID {pid})")
    except ProcessLookupError:
        print("Tunnel process already dead")

    _cleanup_pid_file()


def status() -> dict:
    """Get the current tunnel status.

    Returns a dict with alive, pid, port, and uptime.
    """
    if not is_alive():
        return {"alive": False, "pid": None, "port": LOCAL_PORT, "uptime": None}

    with open(PID_FILE) as f:
        pid = int(f.read().strip())

    mtime = os.path.getmtime(PID_FILE)
    uptime_seconds = int(datetime.now(timezone.utc).timestamp() - mtime)
    uptime = _format_uptime(uptime_seconds)

    return {"alive": True, "pid": pid, "port": LOCAL_PORT, "uptime": uptime}


def _cleanup_pid_file() -> None:
    """Remove the PID file if it exists."""
    try:
        os.remove(PID_FILE)
    except FileNotFoundError:
        pass
