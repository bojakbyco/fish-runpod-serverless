from fish_runpod_tts import handler


class DummyManager:
    def __init__(self):
        self.payloads = []

    def synthesize(self, payload):
        self.payloads.append(payload)
        return b"wav-bytes"


def test_generate_audio(monkeypatch):
    dummy = DummyManager()
    monkeypatch.setattr(handler, "MANAGER", dummy)

    result = handler.generate_audio(
        {
            "input": {
                "text": "hello",
                "format": "wav",
                "reference_id": "speaker-1",
                "seed": 7,
            }
        }
    )

    assert result["format"] == "wav"
    assert result["bytes"] == len(b"wav-bytes")
    assert result["audio_base64"] == "d2F2LWJ5dGVz"
    assert dummy.payloads[0]["reference_id"] == "speaker-1"
    assert dummy.payloads[0]["seed"] == 7


def test_generate_audio_requires_text():
    try:
        handler.generate_audio({"input": {}})
    except ValueError as exc:
        assert "input.text" in str(exc)
    else:
        raise AssertionError("expected ValueError")
