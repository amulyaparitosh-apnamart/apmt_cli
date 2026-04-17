from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from typing import Optional

import questionary


def get_all_namespaces() -> list[str]:
    """Fetches all Kubernetes namespaces using kubectl.

    This function executes the 'kubectl get namespaces' command to retrieve a list
    of all available namespaces in the current Kubernetes context. It parses the
    output to return a clean list of namespace names.

    If the `kubectl` command fails (e.g., it's not installed, not in PATH, or
    cannot connect to the cluster) or if no namespaces are found, it prints an
    error message to stderr and terminates the program with an exit code of 1.

    Returns:
        list[str]: A list of all namespace names.
    """
    command = [
        "kubectl",
        "get",
        "namespaces",
        "-o",
        "jsonpath='{.items[*].metadata.name}'",
    ]
    try:
        raw_namespaces = subprocess.check_output(command, text=True).strip()
        if not raw_namespaces:
            raise subprocess.CalledProcessError(1, "kubectl")
        # Remove single quotes and split by spaces
        namespaces = raw_namespaces.strip("'").split()
        return namespaces
    except subprocess.CalledProcessError:
        print("Error: Could not fetch namespaces", file=sys.stderr)
        sys.exit(1)


def get_pods_metadata(namespace: str, app_label: Optional[str] = None) -> dict:
    """Retrieves metadata for Kubernetes pods in a given namespace.

    This function executes a `kubectl get pods` command to fetch metadata.
    It can optionally filter pods by an application label, which is constructed
    as `app=<app_label>-<namespace>`.

    If the `kubectl` command fails or if no pods are found, it prints an error
    to stderr and exits the program with a status code of 1.

    Args:
        namespace (str): The Kubernetes namespace to search for pods.
        app_label (Optional[str]): The base application label for filtering.
            Defaults to None.

    Returns:
        dict: A dictionary containing the metadata of the found pods, parsed
            from the JSON output of the kubectl command.

    Exits:
        1: If the kubectl command fails or if no matching pods are found.
    """
    command = ["kubectl", "get", "pods", "-n", namespace]
    if app_label:
        pod_label = f"{app_label}-{namespace}"
        command.extend(["-l", f"app={pod_label}"])
    command.extend(["-o", "jsonpath='{.items}'"])

    try:
        raw_pods_metadata = subprocess.check_output(command, text=True).strip()
        if not raw_pods_metadata:
            raise subprocess.CalledProcessError(1, "kubectl")
        metadata = json.loads(raw_pods_metadata.strip("'"))
        if not metadata:
            raise subprocess.CalledProcessError(1, "kubectl")
        return metadata
    except subprocess.CalledProcessError:
        error_text = f"Error: Could not find pod in namespace={namespace}"
        if app_label:
            error_text += f" with app-label={pod_label}"  # type: ignore
        print(error_text, file=sys.stderr)
        sys.exit(1)


def _format_age(creation_timestamp: str) -> str:
    """Formats a Kubernetes creation timestamp into a human-readable age string."""
    created = datetime.fromisoformat(creation_timestamp.replace("Z", "+00:00"))
    delta = datetime.now(timezone.utc) - created
    total_seconds = int(delta.total_seconds())

    if total_seconds < 60:
        return f"{total_seconds}s"
    minutes = total_seconds // 60
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    if hours < 24:
        remaining_m = minutes % 60
        return f"{hours}h{remaining_m}m" if remaining_m else f"{hours}h"
    days = hours // 24
    remaining_h = hours % 24
    return f"{days}d{remaining_h}h" if remaining_h else f"{days}d"


def _get_pod_display_info(pod: dict) -> dict:
    """Extracts display info (name, ready, status, restarts, age) from pod metadata."""
    name = pod["metadata"]["name"]
    container_statuses = pod.get("status", {}).get("containerStatuses", [])
    total = len(container_statuses)
    ready = sum(1 for c in container_statuses if c.get("ready", False))
    restarts = sum(c.get("restartCount", 0) for c in container_statuses)
    status = pod.get("status", {}).get("phase", "Unknown")

    # Check for more specific status from container waiting reasons
    for cs in container_statuses:
        waiting = cs.get("state", {}).get("waiting")
        if waiting and waiting.get("reason"):
            status = waiting["reason"]
            break
        terminated = cs.get("state", {}).get("terminated")
        if terminated and terminated.get("reason"):
            status = terminated["reason"]
            break

    age = _format_age(pod["metadata"]["creationTimestamp"])
    return {
        "name": name,
        "ready": f"{ready}/{total}",
        "status": status,
        "restarts": str(restarts),
        "age": age,
    }


def get_pod_name_from_app_label(namespace: str, app_label: str) -> str:
    """Gets the name of a pod matching a given app label in a namespace.

    If multiple pods match, presents an interactive selection prompt showing
    each pod's READY, STATUS, RESTARTS, and AGE.

    Args:
        namespace: The Kubernetes namespace to search within.
        app_label: The value of the 'app' label to filter pods by.

    Returns:
        The name of the selected (or only) pod.

    Exits:
        The program will exit with a status code of 1 if no pods are found.
    """
    pods_metadata = get_pods_metadata(namespace, app_label)
    if not pods_metadata:
        print(
            f"Error: No pods found in namespace={namespace} with app-label={app_label}",
            file=sys.stderr,
        )
        sys.exit(1)

    if len(pods_metadata) == 1:
        return pods_metadata[0]["metadata"]["name"]

    # Multiple pods — show interactive selection
    pods_info = [_get_pod_display_info(pod) for pod in pods_metadata]

    # Calculate column widths for aligned display
    col_widths = {
        "name": max(len(p["name"]) for p in pods_info),
        "ready": max(len(p["ready"]) for p in pods_info),
        "status": max(len(p["status"]) for p in pods_info),
        "restarts": max(len("RESTARTS"), max(len(p["restarts"]) for p in pods_info)),
        "age": max(len(p["age"]) for p in pods_info),
    }

    choices = []
    for info in pods_info:
        label = (
            f"{info['name']:<{col_widths['name']}}  "
            f"READY: {info['ready']:<{col_widths['ready']}}  "
            f"STATUS: {info['status']:<{col_widths['status']}}  "
            f"RESTARTS: {info['restarts']:<{col_widths['restarts']}}  "
            f"AGE: {info['age']}"
        )
        choices.append(questionary.Choice(title=label, value=info["name"]))

    selected = questionary.select(
        f"Multiple pods found for {app_label} in {namespace}. Select one:",
        choices=choices,
    ).ask()

    if selected is None:
        sys.exit(130)

    return selected


def get_app_labels(namespace: str) -> list[str]:
    """Retrieves unique application base labels from pods in a given namespace.

    This function fetches metadata for all pods within the specified Kubernetes
    namespace. It then iterates through each pod, extracts the 'app' label,
    and processes it to get a base application name. The base name is
    determined by taking the part of the label string that precedes the
    namespace name and a trailing hyphen.

    Args:
        namespace: The Kubernetes namespace from which to fetch pod labels.

    Returns:
        A sorted list of unique application base labels found on the pods.
    """
    pods = get_pods_metadata(namespace)
    labels = set()
    for pod in pods:
        app_label = pod.get("metadata", {}).get("labels", {}).get("app")
        if app_label:
            # Extract the app part from the label (before first '-')
            app_label_base = app_label.split(namespace)[0][:-1]
            labels.add(app_label_base)
    return sorted(labels)
