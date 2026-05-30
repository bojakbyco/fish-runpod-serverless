# Fish RunPod Serverless

RunPod Serverless wrapper around **Fish Speech S2 Pro** with two goals:

1. **Fast cold-ish starts** by baking the Fish repo and model weights into the Docker image.
2. **Aggressive GPU release after 10 seconds of inactivity** by shutting down the local Fish API process when idle.

This is designed for the workflow from your note: the app sends text to a RunPod endpoint, the worker boots Fish Speech on demand, returns audio, and then frees GPU memory quickly.

## What this project does

- starts the official `tools/api_server.py` from Fish Speech inside the container
- waits for `/v1/health`
- forwards RunPod jobs to `POST /v1/tts`
- returns audio as `audio_base64`
- kills the local Fish process after `IDLE_TIMEOUT_SECONDS` (default: `10`)

That last step does **not** de-allocate the whole RunPod pod by itself, but it does drop the in-process model/GPU memory pressure so the container is not burning VRAM while idle.

## Files

- `src/fish_runpod_tts/handler.py` — RunPod entrypoint
- `src/fish_runpod_tts/server_manager.py` — starts/stops Fish server and handles idle shutdown
- `scripts/mock_fish_server.py` — tiny local fake Fish server for tests
- `Dockerfile` — production image for RunPod

## Environment variables

| Variable | Default | Purpose |
|---|---:|---|
| `IDLE_TIMEOUT_SECONDS` | `10` | Stop Fish API process after this much idle time |
| `STARTUP_TIMEOUT_SECONDS` | `600` | Wait this long for the model server to become healthy |
| `FISH_BASE_URL` | `http://127.0.0.1:8080` | Internal Fish API base URL |
| `FISH_LISTEN` | `127.0.0.1:8080` | Bind address for the local Fish API server |
| `FISH_LLAMA_CHECKPOINT_PATH` | `/models/s2-pro` | Fish model directory |
| `FISH_DECODER_CHECKPOINT_PATH` | `/models/s2-pro/codec.pth` | Fish decoder checkpoint |
| `FISH_DEVICE` | `cuda` | Device used by Fish server |
| `FISH_HALF` | `true` | Start Fish with `--half` |
| `FISH_COMPILE` | `true` | Start Fish with `--compile` |
| `FISH_SERVER_COMMAND` | unset | Override the full Fish server startup command |

## RunPod request example

```json
{
  "input": {
    "text": "Cześć, to jest test Fish Speech na RunPod.",
    "format": "wav",
    "reference_id": "my-speaker",
    "seed": 42,
    "temperature": 0.7,
    "top_p": 0.8,
    "repetition_penalty": 1.1
  }
}
```

## Local test setup

Create a venv and run tests:

```bash
uv venv --clear .venv
source .venv/bin/activate
uv pip install -e .[dev]
pytest
```

## Running Fish locally on your own PC

For your RTX 5070 Ti specifically, there is one important constraint:

- NVIDIA lists the **RTX 5070 Ti with 16 GB VRAM**
- Fish Audio's install docs recommend **24 GB GPU memory** for inference

So you can absolutely **try Fish locally on your PC**, but for **S2-Pro** you should treat a 5070 Ti as **borderline / likely too small for the full happy path**. The safest expectation is:

- local testing: **yes**
- full S2-Pro production comfort: **not guaranteed**
- if you hit OOM locally, keep local use for experiments and use RunPod for full inference

### Best local-first approach

Use the **official upstream Fish project** locally, and use this repo mainly for the RunPod wrapper.

Upstream local server path:

```bash
git clone https://github.com/fishaudio/fish-speech.git
cd fish-speech
```

Fish docs show these local server options:

```bash
# API server via docker compose
docker compose --profile server up

# Or with compile enabled
COMPILE=1 docker compose --profile server up
```

Default local API:
- `http://localhost:8080/v1/health`
- `http://localhost:8080/v1/tts`

### Lower-risk settings for a 5070 Ti

If you try local GPU inference on a 5070 Ti:

1. start with the **API server**, not WebUI
2. keep **workers=1**
3. prefer **half precision** (`--half`) when starting manually
4. try **without compile first** if compile adds instability on your machine
5. expect the full S2-Pro model to possibly OOM on 16 GB VRAM

Manual upstream server example from Fish docs:

```bash
python tools/api_server.py \
  --llama-checkpoint-path checkpoints/s2-pro \
  --decoder-checkpoint-path checkpoints/s2-pro/codec.pth \
  --listen 0.0.0.0:8080 \
  --workers 1 \
  --half
```

### If local GPU memory is not enough

You still have good fallback options:

- run Fish locally only for setup/tests, and keep real generation on RunPod
- try upstream CPU mode for non-realtime experiments
- use this repo's RunPod wrapper as the production path

## Docker build

By default the Docker build pre-downloads the Fish Speech S2 Pro weights to reduce startup latency.

```bash
docker build -t fish-runpod-serverless .
```

## Deploy to RunPod

1. Build and push this image to a registry.
2. Create a **RunPod Serverless Endpoint** using that image.
3. Set any secrets/env vars in RunPod.
4. Call the endpoint from your app with `input.text`.

## Important note about resource usage

If you want the **RunPod billing unit itself** to scale to zero, use RunPod Serverless autoscaling settings. The 10-second idle shutdown in this repo frees the **Fish process and GPU memory inside the container**, but pod lifecycle policy is still controlled by RunPod.
