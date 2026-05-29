from __future__ import annotations

import socket
import sys
import time

from fish_runpod_tts.server_manager import FishServerManager


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def test_manager_starts_server_synthesizes_and_idles_down():
    port = _free_port()
    manager = FishServerManager(
        command=[sys.executable, "scripts/mock_fish_server.py"],
        base_url=f"http://127.0.0.1:{port}",
        idle_timeout_seconds=1,
        startup_timeout_seconds=10,
        healthcheck_interval_seconds=0.1,
        process_shutdown_grace_seconds=2,
    )

    import os
    old_port = os.environ.get("MOCK_FISH_PORT")
    os.environ["MOCK_FISH_PORT"] = str(port)
    try:
        audio = manager.synthesize({"text": "hello", "format": "wav"})
        assert audio.startswith(b"RIFF")
        assert manager._process is not None
        pid = manager._process.pid
        time.sleep(1.6)
        assert manager._process is None or manager._process.poll() is not None
        assert pid is not None
    finally:
        manager.stop()
        if old_port is None:
            os.environ.pop("MOCK_FISH_PORT", None)
        else:
            os.environ["MOCK_FISH_PORT"] = old_port
