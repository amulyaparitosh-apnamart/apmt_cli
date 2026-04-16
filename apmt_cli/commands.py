import subprocess
import sys
from typing import Iterable, Optional

from .utils import get_pod_name_from_app_label


def list_pods(namespace: str, app_label: Optional[str] = None):
    """Lists Kubernetes pods in a given namespace, with an option to filter by an app label.

    This function executes the `kubectl get pods` command to retrieve a list of pods.
    If an `app_label` is provided, it constructs a specific label selector in the
    format `app=<app_label>-<namespace>-<namespace>` to filter the results.

    The output of the command is printed directly to standard output. If the
    `kubectl` command fails (e.g., namespace not found, kubectl not installed),
    an error message is printed to standard error, and the program exits with a
    status code of 1.

    Args:
        namespace (str): The Kubernetes namespace from which to list the pods.
        app_label (Optional[str]): The base name of the application label used for
            filtering. If provided, pods are filtered by the label
            `app=<app_label>-<namespace>-<namespace>`. Defaults to None.
    """
    try:
        command = ["kubectl", "get", "pods", "-n", namespace]
        if app_label:
            pod_label = f"{app_label}-{namespace}"
            command.extend(["-l", f"app={pod_label}"])
        pods_data = subprocess.check_output(command, text=True).strip()
        print(pods_data)
    except subprocess.CalledProcessError:
        print(f"Error: Could not list pods in namespace={namespace}", file=sys.stderr)
        sys.exit(1)


def exec_shell(namespace: str, app_label: str):
    """Executes an interactive shell in a Kubernetes pod.

    This function finds a pod using the provided namespace and application label,
    then attempts to open an interactive shell session within it using `kubectl exec`.
    It first tries to launch `/bin/bash`. If that fails (and the exit code is not
    130, which corresponds to Ctrl+C), it falls back to attempting to launch
    `/bin/sh`.

    Args:
        namespace (str): The Kubernetes namespace where the pod is located.
        app_label (str): The `app` label of the target pod.

    Raises:
        subprocess.CalledProcessError: If both `/bin/bash` and `/bin/sh` fail
            to execute for reasons other than a user-initiated exit.
    """
    pod_name = get_pod_name_from_app_label(namespace, app_label)
    exec_command = ["kubectl", "exec", "-it", pod_name, "-n", namespace]

    try:
        subprocess.run(exec_command + ["--", "/bin/bash"], check=True)
    except subprocess.CalledProcessError as err:
        if err.returncode == 130:
            return
        print(
            f"Error: Bash shell not found in pod {pod_name}, trying sh shell...",
            file=sys.stderr,
        )
        subprocess.run(exec_command + ["--", "/bin/sh"], check=True)


def stream_server_logs(namespace: str, app_label: str):
    """Streams logs from a Kubernetes pod in real-time.

    This function identifies a pod by its application label within a given
    namespace and then uses `kubectl logs -f` to stream its logs to the
    console. The stream will continue until interrupted.

    If the `kubectl` command fails (e.g., pod not found, permission issues),
    it prints an error message to standard error and exits the program.

    Args:
        namespace (str): The Kubernetes namespace where the pod is running.
        app_label (str): The 'app' label of the pod whose logs are to be streamed.
    """
    pod_name = get_pod_name_from_app_label(namespace, app_label)

    try:
        subprocess.run(["kubectl", "logs", "-f", pod_name, "-n", namespace], check=True)
    except subprocess.CalledProcessError:
        print(f"Error: Could not list pods in namespace={namespace}", file=sys.stderr)
        sys.exit(1)


def django_command(namespace: str, app_label: str, django_command: Iterable[str]):
    """Executes a Django management command inside a Kubernetes pod.

    This function identifies a pod based on its namespace and app label,
    then uses `kubectl exec` to run a specified Django management command
    within that pod's container. The command is executed in an interactive
    terminal session.

    Args:
        namespace: The Kubernetes namespace where the target pod is located.
        app_label: The 'app' label of the Kubernetes pod to execute the
            command in.
        django_command: An iterable of strings representing the Django
            management command and its arguments (e.g., ['migrate', '--noinput']).

    Exits:
        The script will exit with a status code of 1 if the `kubectl exec`
        command fails.
    """
    pod_name = get_pod_name_from_app_label(namespace, app_label)

    django_shell_command = f"python manage.py {' '.join(django_command)}"

    try:
        subprocess.run(
            [
                "kubectl",
                "exec",
                "-it",
                pod_name,
                "-n",
                namespace,
                "--",
                "/bin/bash",
                "-c",
                django_shell_command,
            ],
            check=True,
        )
    except subprocess.CalledProcessError:
        sys.exit(1)


def stream_app_logs(namespace: str, app_label: str, log_file_path: str):
    """Streams logs from a specific file within a Kubernetes pod.

    This function identifies a pod using its application label within a given
    namespace. It then executes `tail -f` on the specified log file inside
    that pod, streaming the output to standard output. The process will
    continue until manually interrupted (e.g., with Ctrl+C).

    If the `kubectl` command fails (e.g., pod not found, file does not exist),
    the script will exit with a status code of 1.

    Args:
        namespace (str): The Kubernetes namespace where the pod is running.
        app_label (str): The 'app' label used to identify the target pod.
        log_file_path (str): The absolute path to the log file within the pod's
            container.
    """
    pod_name = get_pod_name_from_app_label(namespace, app_label)

    try:
        subprocess.run(
            [
                "kubectl",
                "exec",
                "-it",
                pod_name,
                "-n",
                namespace,
                "--",
                "/bin/bash",
                "-c",
                f"tail -f {log_file_path}",
            ],
            check=True,
        )
    except subprocess.CalledProcessError:
        sys.exit(1)
