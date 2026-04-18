from __future__ import annotations

import subprocess
import sys

DEFAULT_PORT = 8080


def _adb_reverse(port: int) -> None:
    """Set up ADB reverse port forwarding."""
    subprocess.run(
        ["adb", "reverse", f"tcp:{port}", f"tcp:{port}"],
        check=True,
    )


def _set_proxy(port: int) -> None:
    """Configure the Android device's HTTP proxy."""
    subprocess.run(
        ["adb", "shell", "settings", "put", "global", "http_proxy", f"127.0.0.1:{port}"],
        check=True,
    )


def _reset_proxy() -> None:
    """Reset the Android device's HTTP proxy to default."""
    subprocess.run(
        ["adb", "shell", "settings", "put", "global", "http_proxy", ":0"],
        check=True,
    )


def _remove_reverse(port: int) -> None:
    """Remove ADB reverse port forwarding."""
    subprocess.run(
        ["adb", "reverse", "--remove", f"tcp:{port}"],
        check=True,
    )


def run_proxy(args) -> None:
    """ADB reverse + set proxy + launch mitmweb. Auto-cleans up on exit."""
    port = args.port

    try:
        _adb_reverse(port)
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to set up ADB reverse. Is adb installed and device connected?", file=sys.stderr)
        sys.exit(1)

    try:
        _set_proxy(port)
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to set device proxy.", file=sys.stderr)
        sys.exit(1)

    print(f"Proxy configured on device (127.0.0.1:{port})")
    print("Launching mitmweb... Press Ctrl+C to stop.\n")

    try:
        subprocess.run(["mitmweb", "--listen-port", str(port)], check=True)
    except FileNotFoundError:
        print("Error: mitmweb not found. Is mitmproxy installed?", file=sys.stderr)
        sys.exit(1)
    except (subprocess.CalledProcessError, KeyboardInterrupt):
        pass
    finally:
        print("\nCleaning up...")
        try:
            _reset_proxy()
            _remove_reverse(port)
            print("Proxy reset and ADB reverse removed.")
        except (FileNotFoundError, subprocess.CalledProcessError):
            print("Warning: Cleanup failed. Run 'apmt proxy stop' manually.", file=sys.stderr)


def start_proxy(args) -> None:
    """Set up ADB reverse and device proxy without launching mitmweb."""
    port = args.port

    try:
        _adb_reverse(port)
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to set up ADB reverse. Is adb installed and device connected?", file=sys.stderr)
        sys.exit(1)

    try:
        _set_proxy(port)
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to set device proxy.", file=sys.stderr)
        sys.exit(1)

    print(f"Proxy configured on device (127.0.0.1:{port})")


def stop_proxy(args) -> None:
    """Reset proxy and remove ADB reverse."""
    port = args.port

    try:
        _reset_proxy()
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to reset device proxy.", file=sys.stderr)
        sys.exit(1)

    try:
        _remove_reverse(port)
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to remove ADB reverse.", file=sys.stderr)
        sys.exit(1)

    print("Proxy reset and ADB reverse removed.")


def reset_proxy(args) -> None:
    """Reset only the device's HTTP proxy setting."""
    try:
        _reset_proxy()
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: Failed to reset device proxy. Is adb installed and device connected?", file=sys.stderr)
        sys.exit(1)

    print("Device proxy reset.")
