"""
ADAPT — Anthropic Claude LLM Provider

Implements LLMProvider using the official Anthropic async client.
Supports structured JSON parsing with Pydantic and fallback error repair.
"""

import json
import time
from typing import Any, Dict, List, Optional, Type, TypeVar

from anthropic import AsyncAnthropic
from pydantic import BaseModel, ValidationError

from app.ai.llm_provider import LLMProvider, LLMResponse
from app.config import get_settings
from app.core.exceptions import LLMError, LLMOutputError
from app.core.logging import get_logger

logger = get_logger("ai.claude")
T = TypeVar("T", bound=BaseModel)


class ClaudeProvider(LLMProvider):
    """Anthropic Claude API integration for text and structured generation."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.claude_api_key
        self.model = model or settings.claude_model
        self.default_temperature = temperature if temperature is not None else settings.claude_temperature
        self.default_max_tokens = max_tokens or settings.claude_max_tokens

        if not self.api_key:
            logger.warning("CLAUDE_API_KEY is not set. Claude calls will fail without API key.")

        self.client = AsyncAnthropic(api_key=self.api_key or "mock-key")

    @staticmethod
    def _strip_code_fences(raw_text: str) -> str:
        stripped = (raw_text or "").strip()
        if stripped.startswith("```"):
            parts = stripped.split("```")
            if len(parts) >= 2:
                stripped = parts[1]
                if stripped.startswith("json"):
                    stripped = stripped[4:]
                stripped = stripped.strip()
        return stripped

    async def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        if not self.api_key or not self.api_key.strip():
            raise LLMError("CLAUDE_API_KEY is not configured. Please add it to backend/.env.")

        start_time = time.time()
        try:
            kwargs: Dict[str, Any] = {
                "model": self.model,
                "max_tokens": max_tokens or self.default_max_tokens,
                "temperature": temperature if temperature is not None else self.default_temperature,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system_prompt:
                kwargs["system"] = system_prompt

            response = await self.client.messages.create(**kwargs)
            latency = time.time() - start_time

            content_text = response.content[0].text if response.content else ""
            usage = response.usage

            return LLMResponse(
                content=content_text,
                prompt_tokens=usage.input_tokens if usage else 0,
                completion_tokens=usage.output_tokens if usage else 0,
                total_tokens=(usage.input_tokens + usage.output_tokens) if usage else 0,
                model=response.model,
                latency_seconds=latency,
            )
        except Exception as e:
            logger.error(f"Claude generate_text error: {e}")
            raise LLMError(f"Claude text generation failed: {str(e)}")

    async def generate_structured(
        self,
        prompt: str,
        schema: Type[T],
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> T:
        """
        Generates structured output adhering to the Pydantic schema.
        Uses schema specification in system prompt; parses JSON from response.
        """
        if not self.api_key or not self.api_key.strip():
            raise LLMOutputError("CLAUDE_API_KEY is not configured. Please add it to backend/.env.")

        sys_msg = (
            system_prompt or "You are an expert academic curriculum and assessment specialist."
        )
        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        instruction = (
            f"{sys_msg}\n\n"
            f"CRITICAL: You MUST respond ONLY with valid JSON matching this exact JSON Schema:\n"
            f"```json\n{schema_json}\n```\n"
            f"Do not include any conversational preamble, explanation, or markdown backticks around the json unless valid."
        )

        temp = temperature if temperature is not None else 0.2
        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=self.default_max_tokens,
                temperature=temp,
                system=instruction,
                messages=[{"role": "user", "content": prompt}],
            )
            raw_text = response.content[0].text if response.content else "{}"
            cleaned_text = self._strip_code_fences(raw_text)

            try:
                data = json.loads(cleaned_text)
                return schema.model_validate(data)
            except (json.JSONDecodeError, ValidationError) as parse_err:
                logger.warning(
                    f"Initial schema validation failed: {parse_err}. Attempting 1 repair retry..."
                )
                repair_prompt = (
                    f"The previous output failed validation:\n{raw_text}\n\n"
                    f"Validation error:\n{str(parse_err)}\n\n"
                    f"Fix the JSON so it strictly matches schema:\n{schema_json}"
                )
                repair_resp = await self.client.messages.create(
                    model=self.model,
                    max_tokens=self.default_max_tokens,
                    temperature=temp,
                    system=instruction,
                    messages=[{"role": "user", "content": repair_prompt}],
                )
                repaired_raw = repair_resp.content[0].text if repair_resp.content else "{}"
                repaired_data = json.loads(self._strip_code_fences(repaired_raw))
                return schema.model_validate(repaired_data)

        except Exception as e:
            logger.error(f"Claude structured generation failed: {e}")
            raise LLMOutputError(
                f"Failed to generate structured data for {schema.__name__}: {str(e)}"
            )
