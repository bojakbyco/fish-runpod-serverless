from __future__ import annotations

import atexit
import base64
import threading
import time
from dataclasses import dataclass, field
from subprocess import Popen
import subprocess
from typing import Any

import requests


class FishServerError(RuntimeError):
    pass


@dataclass
class FishServerManager:
    command: list[str]
    base_url: str
    idle_timeout_seconds: int = 10
    startup_timeout_seconds: int = 600
    healthcheck_interval_seconds: float = 1.0
    process_shutdown_grace_seconds: int = 20
    api_key: str | None = None
    _process: Popen | None = field(default=None, init=False, repr=False)
    _lock: threading.RLock = field(default_factory=threading.RLock, init=False, repr=False)
    _last_activity_monotonic: float = field(default_factory=time.monotonic, init=False, repr=False)
    _stop_event: threading.Event = field(default_factory=threading.Event, init=False, repr=False)
    _watchdog_thread: threading.Thread | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        self._ensure_watchdog_thread()
        atexit.register(self.stop)

    def synthesize(self, payload: dict[str, Any]) -> bytes:
        self.ensure_started()
        response = requests.post(
            f"{self.base_url}/v1/tts",
            json=payload,
            headers=self._headers(),
            timeout=self.startup_timeout_seconds,
        )
        self._mark_activity()

        if response.headers.get("content-type", "").startswith("application/json"):
            raise FishServerError(f"Fish server returned JSON error: {response.text}")

        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise FishServerError(f"Fish server request failed: {response.text}") from exc
        return response.content

    def ensure_started(self) -> None:
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                self._mark_activity()
                return

            self._process = subprocess.Popen(
                self.command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                start_new_session=True,
            )

        self._wait_for_health()
        self._mark_activity()

    def stop(self) -> None:
        with self._lock:
            process = self._process
            self._process = None
        if process is None:
            return
        if process.poll() is not None:
            return

        process.terminate()
        try:
            process.wait(timeout=self.process_shutdown_grace_seconds)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)

    def _wait_for_health(self) -> None:
        deadline = time.monotonic() + self.startup_timeout_seconds
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            process = self._process
            if process is not None and process.poll() is not None:
                logs = self._read_process_output(process)
                raise FishServerError(f"Fish server exited during startup with code {process.returncode}. Logs:\n{logs}")
            try:
                response = requests.get(
                    f"{self.base_url}/v1/health",
                    headers=self._headers(),
                    timeout=5,
                )
                if response.ok:
                    return
            except Exception as exc:  # noqa: BLE001
                last_error = exc
            time.sleep(self.healthcheck_interval_seconds)
        raise FishServerError(f"Fish server did not become healthy within {self.startup_timeout_seconds}s. Last error: {last_error}")

    def _read_process_output(self, process: Popen) -> str:
        if process.stdout is None:
            return "<no stdout captured>"
        try:
            return process.stdout.read()
        except Exception as exc:  # noqa: BLE001
            return f"<failed to read process output: {exc}>"

    def _headers(self) -> dict[str, str]:
        headers = {"accept": "audio/wav"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        return headers

    def _mark_activity(self) -> None:
        self._last_activity_monotonic = time.monotonic()

    def _ensure_watchdog_thread(self) -> None:
        if self._watchdog_thread and self._watchdog_thread.is_alive():
            return
        self._watchdog_thread = threading.Thread(target=self._watchdog_loop, name="fish-server-watchdog", daemon=True)
        self._watchdog_thread.start()

    def _watchdog_loop(self) -> None:
        while not self._stop_event.is_set():
            time.sleep(max(0.2, min(self.idle_timeout_seconds / 2, 1.0)))
            with self._lock:
                process = self._process
                idle_for = time.monotonic() - self._last_activity_monotonic
            if process is not None and process.poll() is None and idle_for >= self.idle_timeout_seconds:
                self.stop()


def audio_bytes_to_base64(audio_bytes: bytes) -> str:
    return base64.b64encode(audio_bytes).decode("utf-8")
