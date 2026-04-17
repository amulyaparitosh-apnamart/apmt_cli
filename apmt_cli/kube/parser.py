import argparse

from .commands import (
    django_command,
    exec_shell,
    list_pods,
    stream_app_logs,
    stream_server_logs,
)
from .completion import app_label_completer, namespace_completer


def register(subparsers) -> None:
    """Attach the `kube` subparser (and its subcommands) to the root parser."""
    kube_parser = subparsers.add_parser("kube", help="Kubernetes pod operations")
    kube_sub = kube_parser.add_subparsers(dest="kube_command", required=True)

    # Parent parser holding the common (namespace, app_label) positional args.
    pod_parent = argparse.ArgumentParser(add_help=False)
    pod_parent.add_argument(
        "namespace",
        help="Kubernetes namespace, e.g. uat",
    ).completer = namespace_completer  # type: ignore[attr-defined]
    pod_parent.add_argument(
        "app_label",
        help="App label, e.g. samaan-api",
    ).completer = app_label_completer  # type: ignore[attr-defined]

    # shell
    shell_parser = kube_sub.add_parser(
        "shell", parents=[pod_parent], help="Open shell in pod"
    )
    shell_parser.set_defaults(
        func=lambda args: exec_shell(args.namespace, args.app_label)
    )

    # server_logs
    server_logs_parser = kube_sub.add_parser(
        "server_logs", parents=[pod_parent], help="Stream logs from pod"
    )
    server_logs_parser.set_defaults(
        func=lambda args: stream_server_logs(args.namespace, args.app_label)
    )

    # app_logs
    app_logs_parser = kube_sub.add_parser(
        "app_logs", parents=[pod_parent], help="Stream logs from django app"
    )
    app_logs_parser.add_argument(
        "-f",
        "--log-file",
        dest="log_file",
        help="Location of the log file inside the pod.",
        default="logs/info_log.log",
    )
    app_logs_parser.set_defaults(
        func=lambda args: stream_app_logs(
            args.namespace, args.app_label, args.log_file
        )
    )

    # pods — does NOT use pod_parent because app_label is optional here.
    pods_parser = kube_sub.add_parser("pods", help="List pods in namespace")
    pods_parser.add_argument(
        "namespace",
        help="Kubernetes namespace, e.g. uat",
    ).completer = namespace_completer  # type: ignore[attr-defined]
    pods_parser.add_argument(
        "app_label",
        nargs="?",
        default=None,
        help="App label, e.g. samaan-api (OPTIONAL)",
    ).completer = app_label_completer  # type: ignore[attr-defined]
    pods_parser.set_defaults(
        func=lambda args: list_pods(args.namespace, args.app_label)
    )

    # dj (django management command)
    django_parser = kube_sub.add_parser(
        "dj", parents=[pod_parent], help="Execute django command"
    )
    django_parser.add_argument(
        "django_command",
        nargs="*",
        help="django command to execute, e.g. shell",
    )
    django_parser.set_defaults(
        func=lambda args: django_command(
            args.namespace, args.app_label, args.django_command
        )
    )
