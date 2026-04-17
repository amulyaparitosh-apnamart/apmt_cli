import subprocess
import sys

from .manifest import (
    PROJECTS_DIR,
    MANIFEST_FILENAME,
    read_manifest,
    require_project_root,
)
from .utils import get_worktree_status


def list_projects(args) -> None:
    """Scan PROJECTS_DIR for projects and display summary."""
    if not PROJECTS_DIR.is_dir():
        print("No projects directory found.", file=sys.stderr)
        sys.exit(1)

    projects = []
    for d in sorted(PROJECTS_DIR.iterdir()):
        manifest_path = d / MANIFEST_FILENAME
        if d.is_dir() and manifest_path.is_file():
            manifest = read_manifest(d)
            projects.append(manifest)

    if not projects:
        print("No projects found.")
        return

    print(f"{'Name':<30} {'Repos':<8} {'Created'}")
    print("-" * 55)
    for p in projects:
        print(f"{p['name']:<30} {len(p['repos']):<8} {p['created_at']}")


def project_status(args) -> None:
    """Show git status of each worktree in the current project."""
    project_root = require_project_root()
    manifest = read_manifest(project_root)

    print(f"Project: {manifest['name']}\n")

    for repo_name in manifest["repos"]:
        wt_path = project_root / repo_name
        status = get_worktree_status(wt_path)

        if status is None:
            print(f"  {repo_name}: MISSING")
            continue

        parts = [f"branch={status['branch']}"]
        if status["dirty"]:
            parts.append("DIRTY")
        else:
            parts.append("clean")
        if status["ahead"]:
            parts.append(f"ahead={status['ahead']}")
        if status["behind"]:
            parts.append(f"behind={status['behind']}")

        print(f"  {repo_name}: {', '.join(parts)}")


def project_info(args) -> None:
    """Display manifest metadata for the current project."""
    project_root = require_project_root()
    manifest = read_manifest(project_root)

    print(f"Name:    {manifest['name']}")
    print(f"Path:    {project_root}")
    print(f"Created: {manifest['created_at']}")
    print(f"Repos:   {len(manifest['repos'])}")
    for repo_name in manifest["repos"]:
        print(f"  - {repo_name}")


def open_project(args) -> None:
    """Open the project folder in an editor."""
    project_root = require_project_root()
    editor = args.editor
    try:
        subprocess.run([editor, str(project_root)], check=True)
    except FileNotFoundError:
        print(f"Error: Editor '{editor}' not found.", file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError:
        print(f"Error: Failed to open project in '{editor}'.", file=sys.stderr)
        sys.exit(1)
