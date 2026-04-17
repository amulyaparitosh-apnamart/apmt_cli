# Design: `apmt db` Command Group

## Context

The team currently uses a set of ad-hoc shell functions to connect to Postgres databases on the dev-uat Kubernetes cluster via `kubectl port-forward` through pgbouncer. The workflow is fragmented across three separate commands (`tunnel-start`, `connect-sd`, `use samaan`), has hardcoded credentials and cluster context, and provides no error recovery or status visibility.

This design ports that functionality into `apmt db` as a proper CLI command group — streamlining the multi-step workflow into a single interactive command while adding tunnel health monitoring, database discovery, and direct query execution.

## Subcommands

| Command | Purpose |
|---------|---------|
| `apmt db connect` | Interactive: start tunnel if needed → select env → select db → open psql |
| `apmt db status` | Show tunnel health, port, PID, uptime, and connection URI |
| `apmt db list` | List available databases via pgbouncer/pg_catalog |
| `apmt db query` | Run a SQL file (`-f`) or inline query (`-c`) |
| `apmt db tunnel start` | Explicitly start the port-forward tunnel |
| `apmt db tunnel stop` | Stop the tunnel and clean up |

## Configuration

Defaults match current shell functions. All overridable via environment variables:

| Setting | Default | Env var |
|---------|---------|---------|
| Cluster context | `gke_apna-mart-dev_asia-south1-a_apnamart-dev-uat-cluster` | `APMT_DB_CONTEXT` |
| Local port | `54391` | `APMT_DB_PORT` |
| PG user | `groot` | `PGUSER` |
| PG password | `grootpass@1234` | `PGPASSWORD` |
| PgBouncer service | `svc/pgbouncer` | `APMT_DB_SERVICE` |
| PgBouncer namespace | `postgres` | `APMT_DB_NAMESPACE` |

## File Structure

```
apmt_cli/db/
├── __init__.py       # from .parser import register
├── parser.py         # register(subparsers) — all subcommands
├── commands.py       # connect, status, list_dbs, query, tunnel_start, tunnel_stop
├── tunnel.py         # TunnelManager class — start/stop/status/is_alive
└── config.py         # Constants, env var overrides, DB name mapping
```

## Detailed Design

### config.py

```python
ENVIRONMENTS = {
    "sd": "supply-dev",
    "su": "supply-uat",
    "cd": "consumer-dev",
    "cu": "consumer-uat",
}

DATABASES = {
    "samaan": "samaan",
    "tez": "pos",
    "history": "samaan_history_",
}
```

Database name is constructed as `f"{db_prefix}{env_code}"` — e.g., `samaansd`, `possu`, `samaan_history_cd`.

Each config constant reads from its env var with a fallback to the hardcoded default.

### tunnel.py — TunnelManager

Manages a single persistent `kubectl port-forward` subprocess.

**Single-tunnel guarantee:**
- `start()` checks `is_alive()` first. If a tunnel is already running, it returns existing tunnel info without starting a new one.
- If PID file exists but process is dead (stale), cleans up PID file and starts fresh.
- PID file at `/tmp/apmt-db-tunnel.pid` acts as a mutex.

**Methods:**
- `start() -> dict` — Spawns `kubectl --context=<ctx> -n postgres port-forward svc/pgbouncer <port>:6432` as a background process. Writes PID to file. Waits ~2s and verifies process is alive. Returns `{"pid": int, "port": int}` or exits with error.
- `stop()` — Reads PID from file, sends SIGTERM, removes PID file.
- `is_alive() -> bool` — Checks PID file exists and `os.kill(pid, 0)` succeeds.
- `status() -> dict` — Returns `{"alive": bool, "pid": int|None, "port": int, "uptime": str|None}`. Uptime derived from PID file mtime.

### commands.py

**`connect(args)`** — The main interactive flow:
1. Check tunnel via `TunnelManager.is_alive()`. Start if not running.
2. Prompt environment via `questionary.select` (sd/su/cd/cu) — shows full names as descriptions.
3. Prompt database via `questionary.select` (samaan/tez/history).
4. Construct DB name and connection URI.
5. Print URI (password masked) for reference.
6. Exec into `psql` via `subprocess.run()` with `PGPASSWORD` env var.

If env (`-e`) and/or db (`-d`) are passed as flags, skip the corresponding prompt.

**`status(args)`** — Display:
```
Tunnel:  active (PID 12345) on localhost:54391
Uptime:  2h15m
URI:     postgresql://groot:***@localhost:54391/samaansd
```
Shows tunnel state. If a previous connect session set env+db, includes the URI. Otherwise just tunnel info.

**`list_dbs(args)`** — Ensures tunnel is alive, connects via psql to pgbouncer, runs `SHOW DATABASES;` or queries `pg_catalog.pg_database`, prints results.

**`query(args)`** — Accepts `-e` (env), `-d` (db), and either `-f <file>` or `-c <sql>`. Prompts for env/db if not provided. Runs `psql -f` or `psql -c` through the tunnel.

**`tunnel_start(args)`** / **`tunnel_stop(args)`** — Thin wrappers around `TunnelManager.start()` / `.stop()` with user-facing output.

### parser.py

```python
def register(subparsers):
    db_parser = subparsers.add_parser("db", help="Database tunnel and connection tools")
    db_sub = db_parser.add_subparsers(dest="db_command")

    # connect
    connect_p = db_sub.add_parser("connect", help="Connect to a database interactively")
    connect_p.add_argument("-e", "--env", choices=["sd", "su", "cd", "cu"])
    connect_p.add_argument("-d", "--database", choices=["samaan", "tez", "history"])
    connect_p.set_defaults(func=commands.connect)

    # status
    status_p = db_sub.add_parser("status", help="Show tunnel status and connection URI")
    status_p.set_defaults(func=commands.status)

    # list
    list_p = db_sub.add_parser("list", help="List available databases")
    list_p.set_defaults(func=commands.list_dbs)

    # query
    query_p = db_sub.add_parser("query", help="Run a SQL query or file")
    query_p.add_argument("-e", "--env", choices=["sd", "su", "cd", "cu"])
    query_p.add_argument("-d", "--database", choices=["samaan", "tez", "history"])
    query_group = query_p.add_mutually_exclusive_group(required=True)
    query_group.add_argument("-f", "--file", help="SQL file to execute")
    query_group.add_argument("-c", "--command", help="SQL command to execute")
    query_p.set_defaults(func=commands.query)

    # tunnel start/stop
    tunnel_p = db_sub.add_parser("tunnel", help="Manage the port-forward tunnel")
    tunnel_sub = tunnel_p.add_subparsers(dest="tunnel_command")
    start_p = tunnel_sub.add_parser("start", help="Start the tunnel")
    start_p.set_defaults(func=commands.tunnel_start)
    stop_p = tunnel_sub.add_parser("stop", help="Stop the tunnel")
    stop_p.set_defaults(func=commands.tunnel_stop)
```

### Registration in cli.py

Add `from . import db` and `db.register(subparsers)` alongside existing group registrations.

## Error Handling

- Tunnel start failure (kubectl not found, cluster unreachable): print error to stderr, exit 1.
- Stale PID file: auto-cleanup and restart.
- psql not installed: print actionable error message.
- Ctrl+C during prompts: exit 130 (consistent with kube group).
- Tunnel dies during psql session: psql itself will show connection error — no special handling needed.

## Verification

1. `apmt db tunnel start` → verify PID file created, port-forward process running
2. `apmt db tunnel start` again → verify "already running" message, no duplicate process
3. `apmt db connect` → verify interactive prompts, psql opens
4. `apmt db connect -e sd -d samaan` → verify skips prompts, connects directly
5. `apmt db status` → verify shows tunnel info and URI
6. `apmt db list` → verify shows available databases
7. `apmt db query -e sd -d samaan -c "SELECT 1"` → verify runs query
8. `apmt db query -e sd -d samaan -f test.sql` → verify runs file
9. `apmt db tunnel stop` → verify process killed, PID file removed
10. `apmt db status` after stop → verify shows "not running"
