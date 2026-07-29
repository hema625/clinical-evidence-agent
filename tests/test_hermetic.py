"""The network guard gets its own test.

A guardrail nobody tests is a guardrail that silently stops working — and this one's
failure mode (tests quietly start hitting the real OpenAI/PubMed APIs) is exactly what
the suite is designed to prevent.
"""

from __future__ import annotations

import socket

import pytest

from tests.conftest import NetworkAccessDenied


def test_outbound_connections_are_blocked() -> None:
    with pytest.raises(NetworkAccessDenied, match="no network"):
        socket.create_connection(("eutils.ncbi.nlm.nih.gov", 443), timeout=1)


def test_socket_connect_is_blocked() -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(NetworkAccessDenied):
            sock.connect(("api.openai.com", 443))
    finally:
        sock.close()


def test_loopback_is_still_allowed() -> None:
    """Local Postgres/TestClient traffic must keep working, so loopback is exempt."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    try:
        with socket.create_connection(server.getsockname(), timeout=1) as conn:
            assert conn.fileno() > 0
    finally:
        server.close()
