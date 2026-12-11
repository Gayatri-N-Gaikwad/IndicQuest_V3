"""HTTP client for interacting with a local Ollama server."""

from __future__ import annotations

from typing import Any


class OllamaClient:
    """Lightweight HTTP client wrapping Ollama's generation API."""

    def __init__(self, host: str, model: str, timeout_seconds: int = 120) -> None:
        """Initialize the Ollama client.

        Args:
            host: Base URL of the local Ollama server (e.g., http://localhost:11434).
            model: Model tag pulled in Ollama (e.g., gemma3:12b).
            timeout_seconds: HTTP request timeout in seconds.
        """
        self.host = host.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def health_check(self) -> bool:
        """Verify that the Ollama server is reachable and the model is available.

        Returns:
            True if the server responds and the configured model is listed.
        """
        # TODO: Query GET /api/tags via httpx and confirm self.model is present.
        raise NotImplementedError("OllamaClient.health_check is not yet implemented.")

    def generate_json(self, prompt: str, temperature: float = 0.2) -> dict[str, Any] | list[Any]:
        """Send a prompt to Ollama and parse a structured JSON response.

        Args:
            prompt: Fully rendered prompt string.
            temperature: Sampling temperature for generation.

        Returns:
            Parsed JSON payload returned by the model.
        """
        # TODO: Call POST /api/generate with format='json' (or parse JSON array) and retry on error.
        raise NotImplementedError("OllamaClient.generate_json is not yet implemented.")
