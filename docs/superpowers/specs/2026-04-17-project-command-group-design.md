# Project Command Group

**Date:** 2026-04-17
**Status:** Approved for implementation planning

## Problem

Working on features at ApnaMart often spans multiple repositories (e.g., `samaan-api`, `zeus-web`, `tez-api`). There is no structured way to group the relevant repos for a feature, isolate the work via branches, and scaffold a workspace with documentation and utility folders. Developers end up with ad-hoc directory layouts, inconsistent branch names across repos, and no shared context file for Claude Code.

## Goals

- A `project` command group in `apmt` that scaffolds feature workspaces using git worktrees.
- Interactive repo selection from `~/apnamart/repos/`.
- Consistent branch naming (`f/<project-name>`) across all repos in a project.
- Pre-flight validation before any destructive or mutating git operation — never leave repos in a half-broken state.
- Minimal manifest (`.apmt-project.json`) for project detection and metadata.
- `claude.md` template in each project for Claude Code context.

## Non-goals

- No config file or persistent user settings. Paths are hardcoded constants.
- No tab-completion (argcomplete) for this group — inputs are interactive prompts or filesystem-derived.
- No git operations beyond pull, worktree add, and worktree remove. No commit, push, or merge automation.
- No cross-project operations (e.g., "show all projects that include samaan-api").

## Design

### Subcommand tree

```
apmt project create                # interactive: name, select repos, scaffold, create worktrees
apmt project list                  # scan ~/apnamart/projects/ and list all projects
apmt project status                # git status of each worktree in current project
apmt project info                  # show manifest: name, repos, created date
apmt project add-repo              # interactive: select repos to add, create worktrees
apmt project remove-repo           # interactive: select repos to remove, delete worktrees
apmt project destroy               # remove all worktrees + delete project folder
apmt project open [--editor <ed>]  # open project folder in editor (default: zed)
```

### Context rules

- `create` and `list` work from anywhere.
- All other commands require being inside a project folder, detected by walking up from `cwd` looking for `.apmt-project.json`.
- If not in a project folder: `"Not inside an apmt project. Run this from a project directory."`

### Manifest (`.apmt-project.json`)

```json
{
  "name": "cart-redesign",
  "repos": ["samaan-api", "tez-web", "zeus-web"],
  "created_at": "2026-04-17"
}
```

Minimal — branch name is derived from project name (`f/<name>`), paths are derived from folder structure.

### Project detection

Walk up from `cwd` looking for `.apmt-project.json`. First match is the project root.

### Repo discovery

Scan `~/apnamart/repos/` for directories containing a `.git` folder. Non-git dirs are excluded.

### Hardcoded paths

```python
REPOS_DIR = Path.home() / "apnamart" / "repos"
PROJECTS_DIR = Path.home() / "apnamart" / "projects"
```

### `create` flow

1. Prompt for project name (validated: lowercase, alphanumeric + hyphens only).
2. Show interactive checkbox list of all git repos in `REPOS_DIR` (via `questionary`).
3. Pre-flight checks (see below).
4. For each selected repo: `git -C <repo> pull origin main`, then `git -C <repo> worktree add <project-dir>/<repo-name> -b f/<project-name>`.
5. Create scaffold folders: `scripts/`, `rough/`, `devdocs/`.
6. Create scaffold files: `TODO.md`, `claude.md` (from template).
7. Write `.apmt-project.json`.

### Command behaviors

**`apmt project list`**
- Scan `PROJECTS_DIR` for directories containing `.apmt-project.json`.
- Display: name, repo count, created date for each.

**`apmt project status`**
- For each repo in manifest: run `git -C <worktree-path> status --short`.
- Display per-repo: branch name, clean/dirty, ahead/behind origin.
- If a worktree directory is missing (manually deleted), flag as `MISSING`.

**`apmt project info`**
- Read and display manifest: name, repos list, created date, project path.

**`apmt project add-repo`**
- Show interactive checkbox of repos from `REPOS_DIR` not already in the manifest.
- Pre-flight checks, then: pull main, create worktree with `f/<project-name>` branch.
- Update manifest's `repos` array.

**`apmt project remove-repo`**
- Show interactive checkbox of repos currently in the manifest.
- Pre-flight checks (uncommitted changes warning).
- For each selected: `git worktree remove <worktree-path>`.
- Update manifest's `repos` array.

**`apmt project destroy`**
- Confirmation prompt: `"Destroy project '<name>'? This removes all worktrees and deletes the folder. (y/n)"`
- Pre-flight: check each worktree for uncommitted changes. If dirty, list them and ask `"Proceed anyway? There are uncommitted changes. (y/n)"`.
- For each repo: `git worktree remove <worktree-path>`.
- Delete entire project folder (`shutil.rmtree`).

**`apmt project open [--editor <ed>]`**
- Run `<editor> <project-path>` via `subprocess.run`.
- Default editor: `zed`.

### Pre-flight validation

Every command that modifies state runs a validation pass first. If any repo would fail, report ALL issues upfront before touching anything. No partial execution.

**`create` pre-flight:**
1. Project name doesn't already exist in `PROJECTS_DIR`.
2. For each selected repo:
   - Repo directory exists and is a git repo.
   - `main` branch exists.
   - Branch `f/<project-name>` doesn't already exist.
   - Working tree is clean enough to pull (no merge conflicts).
3. If any check fails: list all issues, abort entirely.

**`add-repo` pre-flight:**
Same per-repo checks as create (main exists, branch name available, clean state).

**`remove-repo` pre-flight:**
1. Worktree directory exists.
2. Worktree has no uncommitted changes.
3. If dirty worktrees found: list them, ask `"Proceed anyway? (y/n)"`.

**`destroy` pre-flight:**
1. Confirmation prompt.
2. Check each worktree for uncommitted changes.
3. If dirty: list with status, ask `"Proceed anyway? There are uncommitted changes. (y/n)"`.

**Unexpected failures (pre-flight passed but execution fails):**
- Stop at the failure point.
- Report: what succeeded, what failed, why.
- For `create`: ask `"Pre-flight passed but creation failed partway. Clean up the incomplete project? (y/n)"`. Yes: remove created worktrees + delete folder. No: leave as-is, print manual cleanup steps.
- For `add-repo`/`remove-repo`: report successes and failures. Manifest is only updated with repos that actually succeeded. Print actionable next steps for failures.

### `claude.md` template

```markdown
# Project: {project_name}

## Purpose
<!-- One-line description of what this feature/initiative is about -->

## Repos
{for each repo: - `repo-name` — (empty, user fills in role)}

## Key Files
<!-- List the important files to look at across repos -->

## Design Decisions
<!-- Record architectural choices and why -->

## Notes
<!-- Anything else relevant -->
```

The `Repos` section is auto-populated with selected repo names.

### Package structure

```
apmt_cli/
  project/
    __init__.py          # re-exports register
    parser.py            # register(subparsers) with all subcommands
    commands.py          # command handlers (create, list, status, etc.)
    utils.py             # git helpers (pull, worktree add/remove, pre-flight checks)
    manifest.py          # read/write .apmt-project.json, project detection
```

Follows the same `register(subparsers)` contract as `kube/`. `cli.py` gets one new import and one `project.register(subparsers)` call.

### New dependency

`questionary` added to `pyproject.toml` alongside `argcomplete`. Supports Python 3.8+.

## Migration

One PR on a feature branch. No behavior changes to existing `kube` commands. `cli.py` gains one import and one register call — nothing else in the existing codebase changes.

## Open questions

None at design time.
