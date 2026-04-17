# apmt-cli

A Python CLI tool to interact with Kubernetes pods for ApnaMart microservices.

## Features
- Open an interactive shell in a pod
- Stream logs from a server or a specific Django app log file
- List pods in a namespace
- Execute Django management commands directly

## Usage

```bash
apmt -h
apmt kube -h

apmt kube shell <namespace> <app_label>
apmt kube app_logs <namespace> <app_label>
```

## Installation

```bash
pip install .
```

## Requirements
- Python 3.8+
- `kubectl` installed and configured
