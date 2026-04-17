# apmt-cli

A Python CLI tool for ApnaMart development workflows.

## Features

### Kubernetes (`apmt kube`)
- Open an interactive shell in a pod
- Stream logs from a server or a specific Django app log file
- List pods in a namespace
- Execute Django management commands directly

### Project Management (`apmt project`)
- Create feature workspaces with git worktrees across multiple repos
- Interactive repo selection
- Consistent branch naming (`f/<project-name>`)
- Pre-flight validation before git operations
- Scaffold with `scripts/`, `rough/`, `devdocs/`, `TODO.md`, `claude.md`

## Usage

```bash
apmt -h

# Kubernetes commands
apmt kube shell <namespace> <app_label>
apmt kube app_logs <namespace> <app_label>

# Project management
apmt project create
apmt project list
apmt project status
apmt project info
apmt project add-repo
apmt project remove-repo
apmt project open
apmt project open --editor code
apmt project destroy
```

## Installation

```bash
pip install .
```

## Requirements
- Python 3.8+
- `kubectl` installed and configured
