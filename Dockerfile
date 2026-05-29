FROM fishaudio/fish-speech:latest

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FISH_BASE_URL=http://127.0.0.1:8080 \
    FISH_LISTEN=127.0.0.1:8080 \
    IDLE_TIMEOUT_SECONDS=10 \
    STARTUP_TIMEOUT_SECONDS=600

WORKDIR /app

RUN python3 -m pip install --no-cache-dir huggingface_hub

ARG PRELOAD_WEIGHTS=1
RUN if [ "$PRELOAD_WEIGHTS" = "1" ]; then \
      hf download fishaudio/s2-pro --local-dir /models/s2-pro; \
    fi

COPY pyproject.toml README.md /app/
COPY src /app/src
RUN python3 -m pip install --no-cache-dir /app

CMD ["python3", "-m", "fish_runpod_tts.handler"]
