# PYTHON_ARGCOMPLETE_OK
import argparse
import sys

import argcomplete

from .commands import (
    django_command, exec_shell, list_pods, stream_app_logs, stream_server_logs)
from .completion import app_label_completer, namespace_completer


def make_parser():
    """
    Creates and configures the main argument parser for the CLI tool.
    """
    parser = argparse.ArgumentParser(
        description="apmt CLI utility for Kubernetes pods.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Create a parent parser to hold common arguments
    parent_parser = argparse.ArgumentParser(add_help=False)
    parent_parser.add_argument(
        "namespace", help="Kubernetes namespace, e.g. uat",
    ).completer = namespace_completer                                                               # type: ignore[attr-defined]
    parent_parser.add_argument(
        "app_label", help="App label, e.g. samaan-api",
    ).completer = app_label_completer                                                               # type: ignore[attr-defined]

    # shell command
    shell_parser = subparsers.add_parser(
        "shell", parents=[parent_parser], help="Open shell in pod")
    shell_parser.set_defaults(
        func=lambda args: exec_shell(args.namespace, args.app_label))

    # server logs command
    server_logs_parser = subparsers.add_parser(
        "server_logs", parents=[parent_parser], help="Stream logs from pod")
    server_logs_parser.set_defaults(
        func=lambda args: stream_server_logs(args.namespace, args.app_label))
    
    # app logs command
    app_logs_parser = subparsers.add_parser(
        "app_logs", parents=[parent_parser], help="Stream logs from django app")
    app_logs_parser.add_argument(
        "-f", "--log-file",
        dest="log_file",
        help="Location of the log file inside the pod.",
        default="logs/info_log.log",
    )
    app_logs_parser.set_defaults(
        func=lambda args: stream_app_logs(args.namespace, args.app_label, args.log_file))

    # pods command
    pods_parser = subparsers.add_parser("pods", help="List pods in namespace")
    pods_parser.add_argument(
        "namespace", help="Kubernetes namespace, e.g. uat",
    ).completer = namespace_completer                                                               # type: ignore[attr-defined]
    pods_parser.add_argument(
        "app_label", nargs="?", default=None,
        help="App label, e.g. samaan-api (OPTIONAL)",
    ).completer = app_label_completer                                                               # type: ignore[attr-defined]
    pods_parser.set_defaults(
        func=lambda args: list_pods(args.namespace, args.app_label))
    
    # django command
    django_parser = subparsers.add_parser(
        "dj", parents=[parent_parser], help="Execute django command")
    django_parser.add_argument(
        "django_command", nargs="*",
        help="django command to execute, e.g. shell",
    )
    django_parser.set_defaults(
        func=lambda args: django_command(args.namespace, args.app_label, args.django_command))

    argcomplete.autocomplete(parser)
    return parser

def run():
    parser = make_parser()
    try:
        args = parser.parse_args()
        args.func(args)
    except KeyboardInterrupt:
        print("\nOperation cancelled by user.", file=sys.stderr)
        sys.exit(0)

if __name__ == "__main__":
    run()
