from __future__ import annotations

from typing import Any

from .config import Settings
from .server_manager import FishServerManager, audio_bytes_to_base64

try:
    import runpod  # type: ignore
except Exception:  # noqa: BLE001
    runpod = None


SETTINGS = Settings()
MANAGER = FishServerManager(
    command=SETTINGS.command(),
    base_url=SETTINGS.fish_base_url,
    idle_timeout_seconds=SETTINGS.idle_timeout_seconds,
    startup_timeout_seconds=SETTINGS.startup_timeout_seconds,
    healthcheck_interval_seconds=SETTINGS.healthcheck_interval_seconds,
    process_shutdown_grace_seconds=SETTINGS.process_shutdown_grace_seconds,
    api_key=SETTINGS.fish_api_key,
)


def _build_request(job_input: dict[str, Any]) -> dict[str, Any]:
    text = (job_input.get("text") or "").strip()
    if not text:
        raise ValueError("input.text is required")

    request_payload: dict[str, Any] = {
        "text": text,
        "format": job_input.get("format", "wav"),
        "chunk_length": int(job_input.get("chunk_length", 200)),
        "latency": job_input.get("latency", "normal"),
        "normalize": bool(job_input.get("normalize", True)),
        "max_new_tokens": int(job_input.get("max_new_tokens", 1024)),
        "top_p": float(job_input.get("top_p", 0.8)),
        "repetition_penalty": float(job_input.get("repetition_penalty", 1.1)),
        "temperature": float(job_input.get("temperature", 0.8)),
        "streaming": False,
        "use_memory_cache": job_input.get("use_memory_cache", "off"),
    }

    if job_input.get("seed") is not None:
        request_payload["seed"] = int(job_input["seed"])

    if job_input.get("reference_id"):
        request_payload["reference_id"] = str(job_input["reference_id"])

    references = job_input.get("references") or []
    if references:
        request_payload["references"] = references

    return request_payload


def generate_audio(job: dict[str, Any]) -> dict[str, Any]:
    job_input = job.get("input", {})
    request_payload = _build_request(job_input)
    audio_bytes = MANAGER.synthesize(request_payload)
    return {
        "audio_base64": audio_bytes_to_base64(audio_bytes),
        "format": request_payload["format"],
        "bytes": len(audio_bytes),
        "idle_timeout_seconds": SETTINGS.idle_timeout_seconds,
    }


def main() -> None:
    if runpod is None:
        raise RuntimeError("runpod package is not installed")
    runpod.serverless.start({"handler": generate_audio})


if __name__ == "__main__":
    main()
