"""Local check: are the docker compose services (Postgres and Jaeger) up? (task T003)

Run after `docker compose -f infra/compose.yaml up -d`:

    python3 pipelines/check_services.py

It uses only the Python standard library, so it works before `uv sync`.

How the Postgres check works: a plain "is the port open?" test would pass for any program on
that port. Instead we send Postgres's 8-byte "SSLRequest" message. A real Postgres server always
answers with one byte, "S" (SSL available) or "N" (no SSL). Any other answer means something
else is listening there.
"""

import os
import socket
import struct
import sys
import urllib.error
import urllib.request

# Postgres SSLRequest: message length (8) then the magic code 80877103, both 4-byte big-endian.
SSL_REQUEST = struct.pack("!II", 8, 80877103)
TIMEOUT_SECONDS = 3.0


def check_postgres(host: str, port: int) -> str | None:
    """Return None when a Postgres server answers on host:port, otherwise a problem message."""
    try:
        with socket.create_connection((host, port), timeout=TIMEOUT_SECONDS) as conn:
            conn.sendall(SSL_REQUEST)
            reply = conn.recv(1)
    except OSError as error:
        return f"Postgres: cannot connect to {host}:{port} ({error}). Is `docker compose up -d` running?"
    if reply in (b"S", b"N"):
        return None
    return f"Postgres: something on {host}:{port} answered, but it is not Postgres (got {reply!r})."


def check_jaeger(url: str) -> str | None:
    """Return None when the Jaeger UI page loads, otherwise a problem message."""
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            if response.status == 200:
                return None
            return f"Jaeger: {url} answered with HTTP {response.status}, expected 200."
    except (urllib.error.URLError, OSError) as error:
        return (
            f"Jaeger: cannot open {url} ({error}). Is `docker compose up -d` running?"
        )


def main() -> int:
    # Same variable names and defaults as infra/compose.yaml.
    host = os.environ.get("POSTGRES_HOST", "localhost")
    port = int(os.environ.get("POSTGRES_PORT", "5432"))
    jaeger_url = os.environ.get("JAEGER_UI_URL", "http://localhost:16686")

    problems = [p for p in (check_postgres(host, port), check_jaeger(jaeger_url)) if p]
    for problem in problems:
        print(f"FAIL {problem}")
    if problems:
        return 1
    print(f"OK Postgres on {host}:{port} and Jaeger UI at {jaeger_url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
