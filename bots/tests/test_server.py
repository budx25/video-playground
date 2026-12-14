import socket

import pytest

from train import server


def test_launch_refuses_a_port_already_in_use(monkeypatch):
    monkeypatch.setattr(server.subprocess, "Popen", lambda *a, **k: pytest.fail("launch spawned a server"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        with pytest.raises(RuntimeError, match="already"):
            server.launch(s.getsockname()[1])
