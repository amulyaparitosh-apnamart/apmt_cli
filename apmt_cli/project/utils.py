from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

from .manifest import REPOS_DIR


def discover_repos() -> list[str]:
    """Return sorted list of directory names in REPOS_DIR that are git repos."""
    if not REPOS_DIR.is_dir():
        return []
    return sorted(
        d.name
        for d in REPOS_DIR.iterdir()
        if d.is_dir() and (d / ".git").exists()
    )


def repo_path(repo_name: str) -> Path:
    """Return the full path to a repo in REPOS_DIR."""
    return REPOS_DIR / repo_name


def branch_name(project_name: str) -> str:
    """Return the worktree branch name for a project."""
    return f"f/{project_name}"


# --- Pre-flight checks ---
# Each check returns a list of (repo_name, error_message) tuples.
# An empty list means all checks passed.


def preflight_create(project_dir: Path, project_name: str, repo_names: list[str]) -> list[tuple[str, str]]:
    """Run all pre-flight checks for project creation.

    Checks per repo:
    - Repo dir exists and is a git repo
    - 'main' branch exists
    - Branch f/<project-name> does not already exist
    - Working tree has no uncommitted changes (clean enough to pull)
    """
    errors = []

    if project_dir.exists():
        errors.append(("", f"Project directory already exists: {project_dir}"))

    for name in repo_names:
        rp = repo_path(name)

        if not rp.is_dir() or not (rp / ".git").exists():
            errors.append((name, "Not a git repository"))
            continue

        # Check main branch exists
        result = subprocess.run(
            ["git", "-C", str(rp), "rev-parse", "--verify", "main"],
            capture_output=True,
        )
        if result.returncode != 0:
            errors.append((name, "'main' branch does not exist"))
            continue

        # Check branch doesn't already exist
        b = branch_name(project_name)
        result = subprocess.run(
            ["git", "-C", str(rp), "rev-parse", "--verify", b],
            capture_output=True,
        )
        if result.returncode == 0:
            errors.append((name, f"Branch '{b}' already exists"))

        # Check working tree is clean
        result = subprocess.run(
            ["git", "-C", str(rp), "status", "--porcelain"],
            capture_output=True, text=True,
        )
        if result.stdout.strip():
            errors.append((name, "Working tree has uncommitted changes"))

    return errors


def preflight_add_repo(project_dir: Path, project_name: str, repo_names: list[str]) -> list[tuple[str, str]]:
    """Run pre-flight checks for adding repos. Same checks as create, minus the project-dir-exists check."""
    errors = []
    for name in repo_names:
        rp = repo_path(name)

        if not rp.is_dir() or not (rp / ".git").exists():
            errors.append((name, "Not a git repository"))
            continue

        result = subprocess.run(
            ["git", "-C", str(rp), "rev-parse", "--verify", "main"],
            capture_output=True,
        )
        if result.returncode != 0:
            errors.append((name, "'main' branch does not exist"))
            continue

        b = branch_name(project_name)
        result = subprocess.run(
            ["git", "-C", str(rp), "rev-parse", "--verify", b],
            capture_output=True,
        )
        if result.returncode == 0:
            errors.append((name, f"Branch '{b}' already exists"))

        result = subprocess.run(
            ["git", "-C", str(rp), "status", "--porcelain"],
            capture_output=True, text=True,
        )
        if result.stdout.strip():
            errors.append((name, "Working tree has uncommitted changes"))

    return errors


def preflight_remove_repo(project_dir: Path, repo_names: list[str]) -> list[tuple[str, str]]:
    """Check for uncommitted changes in worktrees about to be removed.

    Returns list of (repo_name, error_message) for repos with dirty worktrees.
    Unlike create/add preflight, dirty worktrees here are warnings (user can proceed).
    """
    warnings = []
    for name in repo_names:
        wt = project_dir / name
        if not wt.is_dir():
            continue  # already gone, nothing to warn about
        result = subprocess.run(
            ["git", "-C", str(wt), "status", "--porcelain"],
            capture_output=True, text=True,
        )
        if result.stdout.strip():
            warnings.append((name, "Has uncommitted changes"))
    return warnings


def preflight_destroy(project_dir: Path, repo_names: list[str]) -> list[tuple[str, str]]:
    """Check all worktrees for uncommitted changes before destroy. Same as remove preflight."""
    return preflight_remove_repo(project_dir, repo_names)


# --- Git operations ---


def pull_main(repo_name: str) -> None:
    """Pull latest main in the source repo. Raises CalledProcessError on failure."""
    rp = repo_path(repo_name)
    subprocess.run(
        ["git", "-C", str(rp), "pull", "origin", "main"],
        check=True,
    )


def create_worktree(repo_name: str, worktree_dest: Path, project_name: str) -> None:
    """Create a git worktree for the repo at worktree_dest with branch f/<project-name>.

    Raises CalledProcessError on failure.
    """
    rp = repo_path(repo_name)
    b = branch_name(project_name)
    subprocess.run(
        ["git", "-C", str(rp), "worktree", "add", str(worktree_dest), "-b", b],
        check=True,
    )


def remove_worktree(repo_name: str, worktree_path: Path) -> None:
    """Remove a git worktree. Raises CalledProcessError on failure."""
    rp = repo_path(repo_name)
    subprocess.run(
        ["git", "-C", str(rp), "worktree", "remove", str(worktree_path), "--force"],
        check=True,
    )


def get_worktree_status(worktree_path: Path) -> Optional[dict]:
    """Get git status info for a worktree. Returns None if the worktree dir doesn't exist.

    Returns dict with keys: branch, dirty (bool), ahead (int), behind (int).
    """
    if not worktree_path.is_dir():
        return None

    # Get branch name
    result = subprocess.run(
        ["git", "-C", str(worktree_path), "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True, text=True,
    )
    branch_str = result.stdout.strip() if result.returncode == 0 else "unknown"

    # Check dirty
    result = subprocess.run(
        ["git", "-C", str(worktree_path), "status", "--porcelain"],
        capture_output=True, text=True,
    )
    dirty = bool(result.stdout.strip())

    # Ahead/behind
    ahead, behind = 0, 0
    result = subprocess.run(
        ["git", "-C", str(worktree_path), "rev-list", "--left-right", "--count", "HEAD...@{upstream}"],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        parts = result.stdout.strip().split()
        if len(parts) == 2:
            ahead, behind = int(parts[0]), int(parts[1])

    return {"branch": branch_str, "dirty": dirty, "ahead": ahead, "behind": behind}
