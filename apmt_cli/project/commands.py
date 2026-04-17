from __future__ import annotations

import shutil
import subprocess
import sys

import questionary

from .manifest import (
    PROJECTS_DIR,
    MANIFEST_FILENAME,
    create_manifest,
    read_manifest,
    require_project_root,
    write_manifest,
)
from .utils import (
    create_worktree,
    discover_repos,
    get_worktree_status,
    preflight_add_repo,
    preflight_create,
    preflight_destroy,
    preflight_remove_repo,
    pull_main,
    remove_worktree,
    repo_path,
)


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


CLAUDE_MD_TEMPLATE = """\
# Project: {project_name}

## Purpose
<!-- One-line description of what this feature/initiative is about -->

## Repos
{repos_section}

## Key Files
<!-- List the important files to look at across repos -->

## Design Decisions
<!-- Record architectural choices and why -->

## Notes
<!-- Anything else relevant -->
"""


def _validate_project_name(name: str) -> bool | str:
    """Validate project name: lowercase, alphanumeric + hyphens only."""
    if not name:
        return "Project name cannot be empty"
    if name != name.lower():
        return "Project name must be lowercase"
    if not all(c.isalnum() or c == "-" for c in name):
        return "Project name can only contain letters, numbers, and hyphens"
    if name.startswith("-") or name.endswith("-"):
        return "Project name cannot start or end with a hyphen"
    return True


def _print_preflight_errors(errors: list[tuple[str, str]]) -> None:
    """Print pre-flight errors in a readable format."""
    print("\nPre-flight checks failed:\n", file=sys.stderr)
    for repo_name, message in errors:
        if repo_name:
            print(f"  [{repo_name}] {message}", file=sys.stderr)
        else:
            print(f"  {message}", file=sys.stderr)
    print(file=sys.stderr)


def _scaffold_project(project_dir, project_name: str, repo_names: list[str]) -> None:
    """Create scaffold folders and files in the project directory."""
    for folder in ("scripts", "rough", "devdocs"):
        (project_dir / folder).mkdir(exist_ok=True)

    (project_dir / "TODO.md").touch()

    repos_section = "\n".join(f"- `{name}` —" for name in sorted(repo_names))
    claude_content = CLAUDE_MD_TEMPLATE.format(
        project_name=project_name,
        repos_section=repos_section,
    )
    (project_dir / "claude.md").write_text(claude_content)


def _rollback_create(project_dir, project_name: str, completed_repos: list[str]) -> None:
    """Clean up a partially created project."""
    print("\nRolling back...", file=sys.stderr)
    for name in completed_repos:
        wt_path = project_dir / name
        if wt_path.is_dir():
            try:
                remove_worktree(name, wt_path)
                print(f"  Removed worktree: {name}", file=sys.stderr)
            except subprocess.CalledProcessError:
                print(f"  Warning: Could not remove worktree for {name}. Manual cleanup needed: git -C {repo_path(name)} worktree remove {wt_path}", file=sys.stderr)
    if project_dir.is_dir():
        shutil.rmtree(project_dir)
        print(f"  Deleted project directory: {project_dir}", file=sys.stderr)
    print("Rollback complete.", file=sys.stderr)


def create_project(args) -> None:
    """Interactive project creation: prompt for name, select repos, validate, scaffold."""
    # 1. Prompt for project name
    name = questionary.text(
        "Project name:",
        validate=_validate_project_name,
    ).ask()

    if name is None:  # user cancelled (Ctrl+C)
        return

    # 2. Select repos
    available_repos = discover_repos()
    if not available_repos:
        print("Error: No git repositories found in repos directory.", file=sys.stderr)
        sys.exit(1)

    selected = questionary.checkbox(
        "Select repositories:",
        choices=available_repos,
    ).ask()

    if selected is None:  # user cancelled
        return

    if not selected:
        print("Error: No repositories selected.", file=sys.stderr)
        sys.exit(1)

    project_dir = PROJECTS_DIR / name

    # 3. Pre-flight checks
    errors = preflight_create(project_dir, name, selected)
    if errors:
        _print_preflight_errors(errors)
        sys.exit(1)

    # 4. Create project directory
    project_dir.mkdir(parents=True)

    # 5. Pull main + create worktrees
    completed_repos = []
    try:
        for repo_name in selected:
            print(f"  [{repo_name}] Pulling main...")
            pull_main(repo_name)
            print(f"  [{repo_name}] Creating worktree...")
            create_worktree(repo_name, project_dir / repo_name, name)
            completed_repos.append(repo_name)
    except subprocess.CalledProcessError as e:
        print(f"\nError: Git operation failed for '{repo_name}'.", file=sys.stderr)
        print(f"  {e}", file=sys.stderr)
        cleanup = questionary.confirm(
            "Pre-flight passed but creation failed partway. Clean up the incomplete project?",
            default=True,
        ).ask()
        if cleanup:
            _rollback_create(project_dir, name, completed_repos)
        else:
            print(f"\nProject left in partial state at: {project_dir}", file=sys.stderr)
            print("Manual cleanup may be needed.", file=sys.stderr)
        sys.exit(1)

    # 6. Scaffold
    _scaffold_project(project_dir, name, selected)

    # 7. Write manifest
    manifest = create_manifest(name, selected)
    write_manifest(project_dir, manifest)

    print(f"\nProject '{name}' created at {project_dir}")
    print(f"  Repos: {', '.join(selected)}")
    print(f"  Branch: f/{name}")


def add_repo(args) -> None:
    """Interactive repo addition to an existing project."""
    project_root = require_project_root()
    manifest = read_manifest(project_root)
    project_name = manifest["name"]

    # Show repos not already in this project
    all_repos = discover_repos()
    existing = set(manifest["repos"])
    available = [r for r in all_repos if r not in existing]

    if not available:
        print("All available repositories are already in this project.")
        return

    selected = questionary.checkbox(
        "Select repositories to add:",
        choices=available,
    ).ask()

    if selected is None:  # user cancelled
        return

    if not selected:
        print("No repositories selected.")
        return

    # Pre-flight
    errors = preflight_add_repo(project_root, project_name, selected)
    if errors:
        _print_preflight_errors(errors)
        sys.exit(1)

    # Execute
    succeeded = []
    for repo_name in selected:
        try:
            print(f"  [{repo_name}] Pulling main...")
            pull_main(repo_name)
            print(f"  [{repo_name}] Creating worktree...")
            create_worktree(repo_name, project_root / repo_name, project_name)
            succeeded.append(repo_name)
        except subprocess.CalledProcessError as e:
            print(f"\nError: Git operation failed for '{repo_name}': {e}", file=sys.stderr)
            print(f"  Skipping {repo_name}. Continuing with remaining repos.", file=sys.stderr)

    # Update manifest with only successful additions
    if succeeded:
        manifest["repos"] = sorted(set(manifest["repos"]) | set(succeeded))
        write_manifest(project_root, manifest)
        print(f"\nAdded: {', '.join(succeeded)}")

    failed = [r for r in selected if r not in succeeded]
    if failed:
        print(f"Failed: {', '.join(failed)}", file=sys.stderr)
        print("Check the errors above and retry for failed repos.", file=sys.stderr)


def remove_repo(args) -> None:
    """Interactive repo removal from an existing project."""
    project_root = require_project_root()
    manifest = read_manifest(project_root)

    if not manifest["repos"]:
        print("No repositories in this project.")
        return

    selected = questionary.checkbox(
        "Select repositories to remove:",
        choices=manifest["repos"],
    ).ask()

    if selected is None:  # user cancelled
        return

    if not selected:
        print("No repositories selected.")
        return

    # Pre-flight: check for uncommitted changes
    warnings = preflight_remove_repo(project_root, selected)
    if warnings:
        print("\nWarning: The following repos have uncommitted changes:\n", file=sys.stderr)
        for repo_name, message in warnings:
            print(f"  [{repo_name}] {message}", file=sys.stderr)
        proceed = questionary.confirm(
            "\nProceed anyway?",
            default=False,
        ).ask()
        if not proceed:
            print("Aborted.")
            return

    # Execute
    succeeded = []
    for repo_name in selected:
        wt_path = project_root / repo_name
        try:
            if wt_path.is_dir():
                remove_worktree(repo_name, wt_path)
            succeeded.append(repo_name)
            print(f"  Removed: {repo_name}")
        except subprocess.CalledProcessError as e:
            print(f"\nError: Could not remove worktree for '{repo_name}': {e}", file=sys.stderr)

    # Update manifest
    if succeeded:
        manifest["repos"] = sorted(set(manifest["repos"]) - set(succeeded))
        write_manifest(project_root, manifest)

    failed = [r for r in selected if r not in succeeded]
    if failed:
        print(f"\nFailed to remove: {', '.join(failed)}", file=sys.stderr)


def destroy_project(args) -> None:
    """Destroy a project: remove all worktrees and delete the project folder."""
    project_root = require_project_root()
    manifest = read_manifest(project_root)
    project_name = manifest["name"]

    # Confirmation
    confirm = questionary.confirm(
        f"Destroy project '{project_name}'? This removes all worktrees and deletes the folder.",
        default=False,
    ).ask()

    if not confirm:
        print("Aborted.")
        return

    # Pre-flight: check for dirty worktrees
    warnings = preflight_destroy(project_root, manifest["repos"])
    if warnings:
        print("\nWarning: The following repos have uncommitted changes:\n", file=sys.stderr)
        for repo_name, message in warnings:
            print(f"  [{repo_name}] {message}", file=sys.stderr)
        proceed = questionary.confirm(
            "\nProceed anyway? There are uncommitted changes.",
            default=False,
        ).ask()
        if not proceed:
            print("Aborted.")
            return

    # Remove worktrees
    for repo_name in manifest["repos"]:
        wt_path = project_root / repo_name
        if wt_path.is_dir():
            try:
                remove_worktree(repo_name, wt_path)
                print(f"  Removed worktree: {repo_name}")
            except subprocess.CalledProcessError as e:
                print(f"  Warning: Could not remove worktree for {repo_name}: {e}", file=sys.stderr)
                print(f"  Manual cleanup: git -C {repo_path(repo_name)} worktree remove {wt_path}", file=sys.stderr)

    # Delete project folder
    shutil.rmtree(project_root)
    print(f"\nProject '{project_name}' destroyed.")
