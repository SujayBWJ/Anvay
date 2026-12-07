import json
from typing import Any
from urllib.parse import urljoin

import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings


class LLMUnavailable(Exception):
    pass


class LLMClient:
    def complete_json(
        self,
        system: str,
        user: str,
        schema: type[BaseModel],
        timeout: float = 20,
    ) -> dict[str, Any]:
        settings = get_settings()
        if settings.LLM_PROVIDER != "anthropic" or not settings.LLM_API_KEY:
            raise LLMUnavailable("The configured language model is unavailable.")
        if not settings.LLM_MODEL:
            raise LLMUnavailable("No language-model identifier is configured.")
        request_body = {
            "model": settings.LLM_MODEL,
            "max_tokens": 2000,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        try:
            response = httpx.post(
                urljoin("https://api.anthropic.com", "/v1/messages"),
                headers={
                    "x-api-key": settings.LLM_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=request_body,
                timeout=timeout,
            )
            response.raise_for_status()
            payload = response.json()
            text = "".join(
                block.get("text", "")
                for block in payload.get("content", [])
                if isinstance(block, dict) and block.get("type") == "text"
            )
            parsed = json.loads(text)
            validated = schema.model_validate(parsed)
        except (
            httpx.HTTPError,
            json.JSONDecodeError,
            ValidationError,
            TypeError,
            ValueError,
        ) as error:
            raise LLMUnavailable("The language-model response was unavailable or invalid.") from error
        return validated.model_dump(mode="json")
