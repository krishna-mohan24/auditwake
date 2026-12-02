"""Tests for the local services check (pipelines/check_services.py, task T003).

These use tiny fake servers on free local ports, so they need no Docker.
"""

import socket
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipelines"))

import check_services


def _fake_tcp_server(reply: bytes) -> tuple[socket.socket, int]:
    """Start a one-connection server that reads the request and sends `reply`."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    def serve() -> None:
        conn, _ = server.accept()
        with conn:
            conn.recv(8)
            conn.sendall(reply)

    threading.Thread(target=serve, daemon=True).start()
    return server, server.getsockname()[1]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.mark.parametrize("reply", [b"S", b"N"])
def test_postgres_ok_when_server_answers_ssl_request(reply: bytes) -> None:
    server, port = _fake_tcp_server(reply)
    with server:
        assert check_services.check_postgres("127.0.0.1", port) is None


def test_postgres_fails_when_something_else_answers() -> None:
    server, port = _fake_tcp_server(b"HTTP/1.1 400 Bad Request\r\n")
    with server:
        problem = check_services.check_postgres("127.0.0.1", port)
    assert problem is not None and "not Postgres" in problem


def test_postgres_fails_when_nothing_listens() -> None:
    problem = check_services.check_postgres("127.0.0.1", _free_port())
    assert problem is not None and "cannot connect" in problem


@pytest.fixture
def http_server() -> Iterator[tuple[HTTPServer, int]]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200 if self.path == "/" else 404)
            self.end_headers()

        def log_message(self, *args: object) -> None:  # keep test output quiet
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server, server.server_address[1]
    server.shutdown()
    server.server_close()


def test_jaeger_ok_when_page_loads(http_server: tuple[HTTPServer, int]) -> None:
    _, port = http_server
    assert check_services.check_jaeger(f"http://127.0.0.1:{port}/") is None


def test_jaeger_fails_on_error_status(http_server: tuple[HTTPServer, int]) -> None:
    _, port = http_server
    problem = check_services.check_jaeger(f"http://127.0.0.1:{port}/missing")
    assert problem is not None and "Jaeger" in problem


def test_jaeger_fails_when_nothing_listens() -> None:
    problem = check_services.check_jaeger(f"http://127.0.0.1:{_free_port()}/")
    assert problem is not None and "cannot open" in problem
