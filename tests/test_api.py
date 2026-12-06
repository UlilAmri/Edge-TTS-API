import pytest
from fastapi.testclient import TestClient

import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "OUTPUT_DIR", str(tmp_path))
    return TestClient(main.app)


def test_health_and_voice_listing(client):
    assert client.get("/health").json()["status"] == "healthy"
    assert len(client.get("/voices").json()) == 4


@pytest.mark.parametrize("payload", [
    {"text": "   "},
    {"text": "x" * (main.MAX_TEXT_LENGTH + 1)},
    {"text": "hello", "output_format": "wav;bad"},
    {"text": "hello", "rate": "999%"},
])
def test_invalid_requests_are_rejected(client, payload):
    assert client.post("/tts", json=payload).status_code == 422


def test_batch_limit_is_enforced(client):
    response = client.post("/tts/batch", json=[{"text": "hello"}] * 11)
    assert response.status_code == 422


def test_audio_id_is_validated(client):
    assert client.get("/audio/../../etc/passwd").status_code == 404


def test_synthesis_and_exact_audio_download(client, monkeypatch):
    class FakeCommunicate:
        def __init__(self, **kwargs):
            pass

        async def save(self, path):
            with open(path, "wb") as audio:
                audio.write(b"fake audio")

    monkeypatch.setattr(main.edge_tts, "Communicate", FakeCommunicate)
    response = client.post("/tts", json={"text": "Halo dunia"})
    assert response.status_code == 200
    audio_id = response.json()["audio_id"]
    assert client.get(f"/audio/{audio_id}").content == b"fake audio"
    assert client.get(f"/audio/x{audio_id}").status_code == 404