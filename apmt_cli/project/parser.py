from .commands import (
    add_repo,
    create_project,
    destroy_project,
    list_projects,
    open_project,
    project_info,
    project_status,
    remove_repo,
)


def register(subparsers) -> None:
    """Attach the `project` subparser (and its subcommands) to the root parser."""
    project_parser = subparsers.add_parser(
        "project", help="Manage feature workspaces with git worktrees"
    )
    project_sub = project_parser.add_subparsers(dest="project_command", required=True)

    # create
    create_parser = project_sub.add_parser("create", help="Create a new project")
    create_parser.set_defaults(func=create_project)

    # list
    list_parser = project_sub.add_parser("list", help="List all projects")
    list_parser.set_defaults(func=list_projects)

    # status
    status_parser = project_sub.add_parser(
        "status", help="Show git status of project worktrees"
    )
    status_parser.set_defaults(func=project_status)

    # info
    info_parser = project_sub.add_parser("info", help="Show project metadata")
    info_parser.set_defaults(func=project_info)

    # add-repo
    add_repo_parser = project_sub.add_parser(
        "add-repo", help="Add repositories to the project"
    )
    add_repo_parser.set_defaults(func=add_repo)

    # remove-repo
    remove_repo_parser = project_sub.add_parser(
        "remove-repo", help="Remove repositories from the project"
    )
    remove_repo_parser.set_defaults(func=remove_repo)

    # destroy
    destroy_parser = project_sub.add_parser(
        "destroy", help="Destroy the project and remove all worktrees"
    )
    destroy_parser.set_defaults(func=destroy_project)

    # open
    open_parser = project_sub.add_parser(
        "open", help="Open project in editor"
    )
    open_parser.add_argument(
        "--editor",
        default="zed",
        help="Editor to open with (default: zed)",
    )
    open_parser.set_defaults(func=open_project)
