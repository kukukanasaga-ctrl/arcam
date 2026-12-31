"""Single-instance guard for the bot and admin server.

Binding a socket to a fixed local port is a simple, cross-platform way to
ensure only one copy of a process runs at a time. The second copy fails to
bind and exits instead of fighting the first one.
"""

import socket
import sys

_locks = {}


def acquire(name: str, port: int) -> None:
    """Acquire a single-instance lock. Exit the process if already locked."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", port))
        sock.listen(1)
    except OSError:
        print(f"{name} is already running. Stop the other instance first.", file=sys.stderr)
        sys.exit(1)
    _locks[name] = sock  # keep reference so the socket stays open