# PYTHON_ARGCOMPLETE_OK
import argparse
import sys

import argcomplete

from . import db, kube, project, proxy


def make_parser():
    """Create and configure the root CLI argument parser."""
    parser = argparse.ArgumentParser(description="apmt CLI utility.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    db.register(subparsers)
    kube.register(subparsers)
    project.register(subparsers)
    proxy.register(subparsers)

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
