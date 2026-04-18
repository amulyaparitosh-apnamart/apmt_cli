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
