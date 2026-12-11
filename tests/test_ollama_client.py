from __future__ import annotations

import pytest

from indicquest.generation.ollama_client import OllamaClient


def test_ollama_client_init_strips_trailing_slash() -> None:
    client = OllamaClient(host="http://localhost:11434/", model="gemma3:12b")
    assert client.host == "http://localhost:11434"
    assert client.model == "gemma3:12b"


def test_ollama_client_stubs_raise_not_implemented() -> None:
    client = OllamaClient(host="http://localhost:11434", model="gemma3:12b")
    with pytest.raises(NotImplementedError):
        client.health_check()
    with pytest.raises(NotImplementedError):
        client.generate_json("Return JSON")
