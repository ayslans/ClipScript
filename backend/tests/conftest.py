import json

import pytest
from helpers import SECRET, open_client, write_week


@pytest.fixture(autouse=True)
def no_real_services(monkeypatch):
    """O .env do desenvolvedor pode trazer valores reais; nenhum teste consulta o Coverr nem produz sozinho."""
    monkeypatch.setenv("COVERR_API_KEY", "")
    monkeypatch.setenv("PRODUCAO_AUTOMATICA", "")


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "teste")
    monkeypatch.setenv("API_JWT_SECRET", SECRET)
    monkeypatch.setenv("API_USER", "ana")
    monkeypatch.setenv("API_PASSWORD", "senha-de-teste")
    voice = tmp_path / "voices" / "default"
    voice.mkdir(parents=True)
    (voice / "timbre.safetensors").touch()
    note = {"word": "oi", "start": 0, "end": 1, "note": "Dó3", "midi": 48.0, "loudness_db": -20.0}
    (voice / "partitura.json").write_text(json.dumps({"median_midi": 48.0, "notes": [note]}), encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(root):
    with open_client(root) as test_client:
        yield test_client


@pytest.fixture
def folder(tmp_path_factory, monkeypatch):
    path = tmp_path_factory.mktemp("drive")
    monkeypatch.setenv("DRIVE_FOLDER", str(path))
    monkeypatch.setattr("os.path.ismount", lambda target: True)
    write_week(path)
    return path
