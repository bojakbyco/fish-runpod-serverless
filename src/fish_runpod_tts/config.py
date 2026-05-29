from __future__ import annotations

import os
import shlex
from dataclasses import dataclass


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    fish_base_url: str = os.getenv("FISH_BASE_URL", "http://127.0.0.1:8080")
    fish_listen: str = os.getenv("FISH_LISTEN", "127.0.0.1:8080")
    fish_llama_checkpoint_path: str = os.getenv("FISH_LLAMA_CHECKPOINT_PATH", "/models/s2-pro")
    fish_decoder_checkpoint_path: str = os.getenv("FISH_DECODER_CHECKPOINT_PATH", "/models/s2-pro/codec.pth")
    fish_device: str = os.getenv("FISH_DEVICE", "cuda")
    fish_half: bool = _env_flag("FISH_HALF", True)
    fish_compile: bool = _env_flag("FISH_COMPILE", True)
    fish_api_key: str | None = os.getenv("FISH_API_KEY") or None
    idle_timeout_seconds: int = int(os.getenv("IDLE_TIMEOUT_SECONDS", "10"))
    startup_timeout_seconds: int = int(os.getenv("STARTUP_TIMEOUT_SECONDS", "600"))
    healthcheck_interval_seconds: float = float(os.getenv("HEALTHCHECK_INTERVAL_SECONDS", "1"))
    process_shutdown_grace_seconds: int = int(os.getenv("PROCESS_SHUTDOWN_GRACE_SECONDS", "20"))
    fish_server_command: str | None = os.getenv("FISH_SERVER_COMMAND")

    def command(self) -> list[str]:
        if self.fish_server_command:
            return shlex.split(self.fish_server_command)

        command = [
            "python3",
            "/app/tools/api_server.py",
            "--llama-checkpoint-path",
            self.fish_llama_checkpoint_path,
            "--decoder-checkpoint-path",
            self.fish_decoder_checkpoint_path,
            "--listen",
            self.fish_listen,
            "--workers",
            "1",
            "--device",
            self.fish_device,
        ]
        if self.fish_half:
            command.append("--half")
        if self.fish_compile:
            command.append("--compile")
        if self.fish_api_key:
            command.extend(["--api-key", self.fish_api_key])
        return command
