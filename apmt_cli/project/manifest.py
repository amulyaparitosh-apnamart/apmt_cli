from __future__ import annotations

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
