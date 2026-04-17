# Project Command Group Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an `apmt project` command group that scaffolds feature workspaces using git worktrees across multiple repos.

**Architecture:** New `apmt_cli/project/` subpackage following the same `register(subparsers)` contract as `kube/`. Five modules: `manifest.py` (JSON I/O + project detection), `utils.py` (git operations + pre-flight checks), `commands.py` (8 command handlers), `parser.py` (argparse wiring), `__init__.py` (re-export). Interactive prompts via `questionary`.

**Tech Stack:** Python 3.8+, argparse, questionary, subprocess (git), json, shutil, pathlib

**Spec:** `docs/superpowers/specs/2026-04-17-project-command-group-design.md`

---

### File Structure

```
apmt_cli/
  project/
    __init__.py          # re-exports register (3 lines)
    manifest.py          # constants, manifest read/write, project detection
    utils.py             # git helpers: discover repos, pre-flight checks, worktree ops
    commands.py          # all 8 command handlers
    parser.py            # register(subparsers) with 8 subcommands
  cli.py                 # MODIFY: add `from . import project` + `project.register(subparsers)`
pyproject.toml           # MODIFY: add `questionary` to dependencies
README.md                # MODIFY: add project command usage
CLAUDE.md                # MODIFY: add project group to architecture section
```

**Note:** This project has no test suite (by design — see CLAUDE.md). Verification is manual smoke testing against real repos. Each task includes specific verification steps.

---

### Task 1: Scaffold package + manifest.py

**Files:**
- Create: `apmt_cli/project/__init__.py`
- Create: `apmt_cli/project/manifest.py`

This is the foundation — constants, manifest I/O, and project detection that every other module depends on.

- [ ] **Step 1: Create `apmt_cli/project/__init__.py`**

```python
from .parser import register

__all__ = ["register"]
```

Note: this will fail to import until `parser.py` exists (Task 6). That's fine — we're building bottom-up.

- [ ] **Step 2: Create `apmt_cli/project/manifest.py`**

```python
import json
from datetime import date
from pathlib import Path
from typing import Optional

REPOS_DIR = Path.home() / "apnamart" / "repos"
PROJECTS_DIR = Path.home() / "apnamart" / "projects"
MANIFEST_FILENAME = ".apmt-project.json"


def find_project_root() -> Optional[Path]:
    """Walk up from cwd looking for .apmt-project.json. Return the directory containing it, or None."""
    current = Path.cwd()
    while True:
        if (current / MANIFEST_FILENAME).is_file():
            return current
        parent = current.parent
        if parent == current:
            return None
        current = parent


def require_project_root() -> Path:
    """Like find_project_root but exits with error if not inside a project."""
    root = find_project_root()
    if root is None:
        import sys
        print("Error: Not inside an apmt project. Run this from a project directory.", file=sys.stderr)
        sys.exit(1)
    return root


def read_manifest(project_root: Path) -> dict:
    """Read and parse the manifest file from a project root."""
    manifest_path = project_root / MANIFEST_FILENAME
    with open(manifest_path) as f:
        return json.load(f)


def write_manifest(project_root: Path, manifest: dict) -> None:
    """Write the manifest dict to .apmt-project.json in the project root."""
    manifest_path = project_root / MANIFEST_FILENAME
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")


def create_manifest(name: str, repos: list) -> dict:
    """Create a new manifest dict."""
    return {
        "name": name,
        "repos": sorted(repos),
        "created_at": date.today().isoformat(),
    }
```

- [ ] **Step 3: Verify manifest module loads**

```bash
cd /Users/amulyaparitosh/apnamart/automations/apmt_cli
python -c "from apmt_cli.project.manifest import REPOS_DIR, PROJECTS_DIR, MANIFEST_FILENAME, find_project_root, read_manifest, write_manifest, create_manifest; print('OK:', REPOS_DIR, PROJECTS_DIR)"
```

Expected: `OK: /Users/amulyaparitosh/apnamart/repos /Users/amulyaparitosh/apnamart/projects`

- [ ] **Step 4: Commit**

```bash
git add apmt_cli/project/__init__.py apmt_cli/project/manifest.py
git commit -m "feat(project): add manifest module with project detection and I/O"
```

---

### Task 2: utils.py — git helpers and pre-flight checks

**Files:**
- Create: `apmt_cli/project/utils.py`

All git subprocess operations and pre-flight validation live here. Commands.py will call these — never subprocess directly.

- [ ] **Step 1: Create `apmt_cli/project/utils.py`**

```python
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
```

- [ ] **Step 2: Verify utils module loads**

```bash
python -c "from apmt_cli.project.utils import discover_repos; print('Repos:', discover_repos())"
```

Expected: prints list of git repo names from `~/apnamart/repos/`.

- [ ] **Step 3: Commit**

```bash
git add apmt_cli/project/utils.py
git commit -m "feat(project): add git helpers and pre-flight validation"
```

---

### Task 3: commands.py — read-only commands

**Files:**
- Create: `apmt_cli/project/commands.py`

Start with the four commands that don't modify state: `list`, `status`, `info`, `open`. These are simpler and let us verify the manifest and utils modules work together.

- [ ] **Step 1: Create `apmt_cli/project/commands.py` with read-only commands**

```python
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
            from .manifest import read_manifest as _read
            manifest = _read(d)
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
```

- [ ] **Step 2: Verify module loads**

```bash
python -c "from apmt_cli.project.commands import list_projects, project_status, project_info, open_project; print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add apmt_cli/project/commands.py
git commit -m "feat(project): add read-only commands (list, status, info, open)"
```

---

### Task 4: commands.py — create command

**Files:**
- Modify: `apmt_cli/project/commands.py`

The `create` command is the most complex handler: interactive prompts, pre-flight checks, git operations, scaffolding, rollback on failure.

- [ ] **Step 1: Add create_project to commands.py**

Add the following imports at the top of `apmt_cli/project/commands.py` (merge with existing imports):

```python
import shutil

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
    preflight_create,
    pull_main,
    remove_worktree,
)
```

Add the following functions after the existing `open_project` function:

```python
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
```

Note: the `from .utils import repo_path` import is needed inside `_rollback_create` for the error message. Add `repo_path` to the imports from `.utils`:

```python
from .utils import (
    create_worktree,
    discover_repos,
    get_worktree_status,
    preflight_create,
    pull_main,
    remove_worktree,
    repo_path,
)
```

- [ ] **Step 2: Verify module loads with new imports**

```bash
pip install questionary && python -c "from apmt_cli.project.commands import create_project; print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add apmt_cli/project/commands.py
git commit -m "feat(project): add create command with interactive prompts and rollback"
```

---

### Task 5: commands.py — add-repo, remove-repo, destroy

**Files:**
- Modify: `apmt_cli/project/commands.py`

The remaining three mutating commands. Each follows the same pattern: interactive selection, pre-flight, execute, update manifest.

- [ ] **Step 1: Add remaining mutating commands to commands.py**

Add the following imports to the existing import block from `.utils`:

```python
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
```

Add the following functions at the end of `apmt_cli/project/commands.py`:

```python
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
```

- [ ] **Step 2: Verify module loads**

```bash
python -c "from apmt_cli.project.commands import add_repo, remove_repo, destroy_project; print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add apmt_cli/project/commands.py
git commit -m "feat(project): add mutating commands (add-repo, remove-repo, destroy)"
```

---

### Task 6: parser.py + wire into cli.py

**Files:**
- Create: `apmt_cli/project/parser.py`
- Modify: `apmt_cli/cli.py`

Wire all 8 subcommands into argparse and register the group with the root CLI.

- [ ] **Step 1: Create `apmt_cli/project/parser.py`**

```python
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
```

- [ ] **Step 2: Modify `apmt_cli/cli.py` to register the project group**

In `apmt_cli/cli.py`, add the import alongside the existing `kube` import:

```python
from . import kube
from . import project
```

And in `make_parser()`, add the registration call after `kube.register(subparsers)`:

```python
    kube.register(subparsers)
    project.register(subparsers)
```

Remove the comment block about future groups (it's now real):

```python
    # Future groups register here, e.g.:
    #   from . import git
    #   git.register(subparsers)
```

- [ ] **Step 3: Verify CLI loads and shows project subcommands**

```bash
python -m apmt_cli.cli --help
```

Expected: shows `{kube,project}` in the subcommand list.

```bash
python -m apmt_cli.cli project --help
```

Expected: shows all 8 subcommands: `{create,list,status,info,add-repo,remove-repo,destroy,open}`.

- [ ] **Step 4: Commit**

```bash
git add apmt_cli/project/parser.py apmt_cli/cli.py
git commit -m "feat(project): wire parser and register with root CLI"
```

---

### Task 7: Add questionary dependency + update docs

**Files:**
- Modify: `pyproject.toml`
- Modify: `README.md`
- Modify: `CLAUDE.md`

- [ ] **Step 1: Add questionary to pyproject.toml**

In `pyproject.toml`, change the dependencies line:

```toml
dependencies = [
    "argcomplete",
    "questionary",
]
```

- [ ] **Step 2: Reinstall in editable mode**

```bash
pip install -e .
```

- [ ] **Step 3: Verify `apmt` entry point works**

```bash
apmt --help
apmt project --help
```

Expected: both show the project subcommands.

- [ ] **Step 4: Update README.md**

Add a `Project Management` section after the existing Kubernetes commands section. Show example usage:

```markdown
### Project Management

```bash
# Create a new feature workspace
apmt project create

# List all projects
apmt project list

# Show project info (run from inside project folder)
apmt project info

# Show git status across all project repos
apmt project status

# Add more repos to the project
apmt project add-repo

# Remove repos from the project
apmt project remove-repo

# Open project in editor
apmt project open
apmt project open --editor code

# Destroy project (removes worktrees + folder)
apmt project destroy
```
```

- [ ] **Step 5: Update CLAUDE.md**

Add the `project/` subpackage to the Architecture section, after the existing `kube/` entries:

```markdown
- `apmt_cli/project/parser.py` — Exposes `register(subparsers)` that attaches the `project` subparser and its eight subcommands (`create`, `list`, `status`, `info`, `add-repo`, `remove-repo`, `destroy`, `open`). No argcomplete completers — all inputs are interactive (questionary) or filesystem-derived.
- `apmt_cli/project/commands.py` — Command handlers. Read-only commands (`list_projects`, `project_status`, `project_info`, `open_project`) and mutating commands (`create_project`, `add_repo`, `remove_repo`, `destroy_project`). Mutating commands run pre-flight validation before any git operations.
- `apmt_cli/project/utils.py` — Git helpers: repo discovery, pre-flight checks (`preflight_create`, `preflight_add_repo`, `preflight_remove_repo`, `preflight_destroy`), and worktree operations (`pull_main`, `create_worktree`, `remove_worktree`, `get_worktree_status`).
- `apmt_cli/project/manifest.py` — Constants (`REPOS_DIR`, `PROJECTS_DIR`), manifest read/write, and project detection (`find_project_root` walks up from cwd looking for `.apmt-project.json`).
```

Update the `cli.py` description to mention `project`:

```markdown
- `apmt_cli/cli.py` — Group-agnostic root entry point. Builds the root parser, calls each group's `register(subparsers)`, and handles `KeyboardInterrupt`. Contains zero group-specific imports beyond `from . import kube` and `from . import project`.
```

Also update the pyproject.toml description mention to include `questionary`:

```markdown
Runtime deps: `argcomplete`, `questionary`. Targets Python 3.8+.
```

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml README.md CLAUDE.md
git commit -m "docs: add project group to README, CLAUDE.md; add questionary dependency"
```

---

### Task 8: Manual smoke test

**Files:** None (verification only)

- [ ] **Step 1: Verify help output**

```bash
apmt --help
apmt project --help
apmt project create --help
apmt project list --help
apmt project status --help
apmt project info --help
apmt project add-repo --help
apmt project remove-repo --help
apmt project destroy --help
apmt project open --help
```

All should display correct help text with no errors.

- [ ] **Step 2: Test create flow**

```bash
apmt project create
```

- Enter project name: `test-smoke`
- Select 2 repos (e.g., `samaan-api`, `tez-api`)
- Verify output shows success, worktrees created, branch `f/test-smoke`

```bash
ls ~/apnamart/projects/test-smoke/
```

Expected: `samaan-api/`, `tez-api/`, `scripts/`, `rough/`, `devdocs/`, `TODO.md`, `claude.md`, `.apmt-project.json`

```bash
cat ~/apnamart/projects/test-smoke/.apmt-project.json
```

Expected: valid JSON with name, repos, created_at.

```bash
cat ~/apnamart/projects/test-smoke/claude.md
```

Expected: template with repo names filled in.

- [ ] **Step 3: Test read-only commands**

```bash
apmt project list
```

Expected: shows `test-smoke` with repo count and date.

```bash
cd ~/apnamart/projects/test-smoke && apmt project info
```

Expected: shows name, path, created date, repo list.

```bash
apmt project status
```

Expected: shows branch, clean status for each repo.

- [ ] **Step 4: Test add-repo and remove-repo**

```bash
cd ~/apnamart/projects/test-smoke && apmt project add-repo
```

Select one more repo. Verify it's added to the manifest and worktree is created.

```bash
apmt project remove-repo
```

Select the repo just added. Verify it's removed from manifest and worktree is deleted.

- [ ] **Step 5: Test destroy**

```bash
cd ~/apnamart/projects/test-smoke && apmt project destroy
```

Confirm destruction. Verify folder is gone:

```bash
ls ~/apnamart/projects/test-smoke/
```

Expected: `No such file or directory`

- [ ] **Step 6: Test error cases**

```bash
# Not in a project folder
cd ~ && apmt project status
```

Expected: `Error: Not inside an apmt project. Run this from a project directory.`

```bash
# Create with duplicate name (create test-smoke again first, then try again)
apmt project create
# Enter "test-smoke" twice — second time should fail pre-flight
```

- [ ] **Step 7: Verify kube commands still work**

```bash
apmt kube --help
```

Expected: all kube subcommands still listed and functional.
