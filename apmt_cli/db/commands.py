from __future__ import annotations

import os
import subprocess
import sys

import questionary

from . import tunnel
from .config import (
    DATABASES,
    ENVIRONMENTS,
    LOCAL_PORT,
    PG_PASSWORD,
    PG_USER,
    build_connection_uri,
    build_db_name,
)


def _ensure_tunnel() -> None:
    """Start the tunnel if it's not already running."""
    if not tunnel.is_alive():
        tunnel.start()


def _select_env(args) -> str:
    """Get environment from args or prompt the user."""
    if args.env:
        return args.env

    choices = [
        questionary.Choice(title=f"{code}  ({name})", value=code)
        for code, name in ENVIRONMENTS.items()
    ]
    selected = questionary.select("Select environment:", choices=choices).ask()
    if selected is None:
        sys.exit(130)
    return selected


def _select_db(args) -> str:
    """Get database from args or prompt the user."""
    if args.database:
        return args.database

    choices = [
        questionary.Choice(title=key, value=key) for key in DATABASES
    ]
    selected = questionary.select("Select database:", choices=choices).ask()
    if selected is None:
        sys.exit(130)
    return selected


def connect(args) -> None:
    """Interactive flow: start tunnel -> select env -> select db -> open psql."""
    _ensure_tunnel()

    env = _select_env(args)
    db = _select_db(args)
    db_name = build_db_name(env, db)
    uri = build_connection_uri(env, db, mask_password=True)

    print(f"Connecting to {db_name} ({ENVIRONMENTS[env]})")
    print(f"URI: {uri}")

    env_vars = os.environ.copy()
    env_vars["PGPASSWORD"] = PG_PASSWORD

    try:
        subprocess.run(
            ["psql", "-U", PG_USER, "-h", "localhost", "-p", str(LOCAL_PORT), "-d", db_name],
            env=env_vars,
            check=True,
        )
    except FileNotFoundError:
        print("Error: psql not found. Is PostgreSQL client installed?", file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError:
        sys.exit(1)


def status(args) -> None:
    """Show tunnel status and connection URI."""
    info = tunnel.status()

    if info["alive"]:
        print(f"Tunnel:  active (PID {info['pid']}) on localhost:{info['port']}")
        print(f"Uptime:  {info['uptime']}")
    else:
        print(f"Tunnel:  not running (port {info['port']})")
        return

    uri = build_connection_uri("sd", "samaan", mask_password=True)
    print(f"URI:     {uri}  (example: sd/samaan)")


def list_dbs(args) -> None:
    """List available databases via the tunnel."""
    _ensure_tunnel()

    env_vars = os.environ.copy()
    env_vars["PGPASSWORD"] = PG_PASSWORD

    try:
        result = subprocess.run(
            [
                "psql",
                "-U", PG_USER,
                "-h", "localhost",
                "-p", str(LOCAL_PORT),
                "-d", "pgbouncer",
                "-c", "SHOW DATABASES;",
            ],
            env=env_vars,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            # Fallback: query postgres catalog
            result = subprocess.run(
                [
                    "psql",
                    "-U", PG_USER,
                    "-h", "localhost",
                    "-p", str(LOCAL_PORT),
                    "-d", "postgres",
                    "-c", "SELECT datname FROM pg_database WHERE datistemplate = false ORDER BY datname;",
                ],
                env=env_vars,
                capture_output=True,
                text=True,
            )
        if result.returncode != 0:
            print("Error: Could not list databases", file=sys.stderr)
            if result.stderr:
                print(result.stderr.strip(), file=sys.stderr)
            sys.exit(1)
        print(result.stdout.strip())
    except FileNotFoundError:
        print("Error: psql not found. Is PostgreSQL client installed?", file=sys.stderr)
        sys.exit(1)


def query(args) -> None:
    """Run a SQL file or inline query."""
    _ensure_tunnel()

    env = _select_env(args)
    db = _select_db(args)
    db_name = build_db_name(env, db)

    env_vars = os.environ.copy()
    env_vars["PGPASSWORD"] = PG_PASSWORD

    psql_cmd = ["psql", "-U", PG_USER, "-h", "localhost", "-p", str(LOCAL_PORT), "-d", db_name]

    if args.file:
        psql_cmd.extend(["-f", args.file])
    else:
        psql_cmd.extend(["-c", args.command])

    try:
        subprocess.run(psql_cmd, env=env_vars, check=True)
    except FileNotFoundError:
        print("Error: psql not found. Is PostgreSQL client installed?", file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError:
        sys.exit(1)


def tunnel_start(args) -> None:
    """Start the port-forward tunnel."""
    tunnel.start()


def tunnel_stop(args) -> None:
    """Stop the port-forward tunnel."""
    tunnel.stop()
