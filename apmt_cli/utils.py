import json
import subprocess
import sys
from typing import Optional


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
        "kubectl", "get", "namespaces",
        "-o", "jsonpath='{.items[*].metadata.name}'"]
    try:
        raw_namespaces = subprocess.check_output(command, text=True).strip()
        if not raw_namespaces:
            raise subprocess.CalledProcessError(1, 'kubectl')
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
    as `app=<app_label>-<namespace>-<namespace>`.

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
            raise subprocess.CalledProcessError(1, 'kubectl')
        metadata = json.loads(raw_pods_metadata.strip("'"))
        if not metadata:
            raise subprocess.CalledProcessError(1, 'kubectl')
        return metadata
    except subprocess.CalledProcessError:
        error_text = f"Error: Could not find pod in namespace={namespace}"
        if app_label:
            error_text += f" with app-label={pod_label}"                                            # type: ignore
        print(error_text, file=sys.stderr)
        sys.exit(1)

def get_pod_name_from_app_label(namespace: str, app_label: str) -> str:
    """Gets the name of the first pod matching a given app label in a namespace.

    Args:
        namespace: The Kubernetes namespace to search within.
        app_label: The value of the 'app' label to filter pods by.

    Returns:
        The name of the first pod found matching the criteria.

    Exits:
        The program will exit with a status code of 1 if no pods are found.
    """
    pods_metadata = get_pods_metadata(namespace, app_label)
    if pods_metadata:
        return pods_metadata[0]['metadata']['name']
    else:
        print(
            f"Error: No pods found in namespace={namespace} with app-label={app_label}",
            file=sys.stderr,
        )
        sys.exit(1)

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
        app_label = pod.get('metadata', {}).get('labels', {}).get('app')
        if app_label:
            # Extract the app part from the label (before first '-')
            app_label_base = app_label.split(namespace)[0][:-1]
            labels.add(app_label_base)
    return sorted(labels)
