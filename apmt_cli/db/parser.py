from __future__ import annotations

from .commands import connect, list_dbs, query, status, tunnel_start, tunnel_stop


def register(subparsers) -> None:
    """Attach the `db` subparser (and its subcommands) to the root parser."""
    db_parser = subparsers.add_parser("db", help="Database tunnel and connection tools")
    db_sub = db_parser.add_subparsers(dest="db_command", required=True)

    # connect
    connect_p = db_sub.add_parser("connect", help="Connect to a database interactively")
    connect_p.add_argument("-e", "--env", choices=["sd", "su", "cd", "cu"],
                           help="Environment (sd/su/cd/cu)")
    connect_p.add_argument("-d", "--database", choices=["samaan", "tez", "history"],
                           help="Database (samaan/tez/history)")
    connect_p.set_defaults(func=connect)

    # status
    status_p = db_sub.add_parser("status", help="Show tunnel status and connection URI")
    status_p.set_defaults(func=status)

    # list
    list_p = db_sub.add_parser("list", help="List available databases")
    list_p.set_defaults(func=list_dbs)

    # query
    query_p = db_sub.add_parser("query", help="Run a SQL query or file")
    query_p.add_argument("-e", "--env", choices=["sd", "su", "cd", "cu"],
                         help="Environment (sd/su/cd/cu)")
    query_p.add_argument("-d", "--database", choices=["samaan", "tez", "history"],
                         help="Database (samaan/tez/history)")
    query_group = query_p.add_mutually_exclusive_group(required=True)
    query_group.add_argument("-f", "--file", help="SQL file to execute")
    query_group.add_argument("-c", "--command", help="SQL command to execute")
    query_p.set_defaults(func=query)

    # tunnel (with start/stop subcommands)
    tunnel_p = db_sub.add_parser("tunnel", help="Manage the port-forward tunnel")
    tunnel_sub = tunnel_p.add_subparsers(dest="tunnel_command", required=True)

    start_p = tunnel_sub.add_parser("start", help="Start the tunnel")
    start_p.set_defaults(func=tunnel_start)

    stop_p = tunnel_sub.add_parser("stop", help="Stop the tunnel")
    stop_p.set_defaults(func=tunnel_stop)
