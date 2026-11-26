"""
Tests for multi-model AI routing, API key validation, no-silent-fallback guarantees,
/api/models/available, and SupervisorAgent model propagation.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from pydantic import BaseModel

from app.ai.claude_provider import ClaudeProvider
from app.ai.factory import get_llm_provider, get_provider_model_name
from app.ai.gemini_provider import GeminiProvider
from app.ai.groq_provider import GroqProvider
from app.ai.openai_provider import OpenAIProvider
from app.config import Settings
from app.core.exceptions import LLMError, LLMOutputError


class _SampleSchema(BaseModel):
    title: str
    count: int


# ─────────────────────────────────────────────────────────────────────────────
# 1. Factory Routing Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestLLMFactoryRouting:
    def test_routes_exact_providers(self):
        assert isinstance(get_llm_provider("gemini"), GeminiProvider)
        assert isinstance(get_llm_provider("groq"), GroqProvider)
        assert isinstance(get_llm_provider("grok"), GroqProvider)
        assert isinstance(get_llm_provider("openai"), OpenAIProvider)
        assert isinstance(get_llm_provider("chatgpt"), OpenAIProvider)
        assert isinstance(get_llm_provider("claude"), ClaudeProvider)
        assert isinstance(get_llm_provider("anthropic"), ClaudeProvider)

    def test_explicit_unknown_provider_does_not_silently_default(self):
        with pytest.raises(LLMError, match="Unsupported AI model provider"):
            get_llm_provider("unknown-model-xyz")

    def test_get_provider_model_name(self):
        assert get_provider_model_name(GeminiProvider())
        assert get_provider_model_name(GroqProvider())
        assert get_provider_model_name(OpenAIProvider())
        assert get_provider_model_name(ClaudeProvider())


# ─────────────────────────────────────────────────────────────────────────────
# 2. No Silent Fallback & API Key Validation Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestProviderKeyValidationAndNoFallback:
    @pytest.mark.asyncio
    async def test_groq_does_not_fallback_to_gemini_on_failure(self):
        provider = GroqProvider(api_key="test-groq-key")
        provider.client = MagicMock()
        provider.client.chat.completions.create = AsyncMock(
            side_effect=RuntimeError("Simulated Groq failure")
        )

        with patch("app.ai.gemini_provider.GeminiProvider") as mock_gemini:
            with pytest.raises(LLMOutputError, match="Failed to generate structured data"):
                await provider.generate_structured("test prompt", _SampleSchema)
            mock_gemini.assert_not_called()

    @pytest.mark.asyncio
    async def test_unconfigured_openai_raises_clear_error(self):
        provider = OpenAIProvider(api_key="")
        provider.api_key = ""
        with pytest.raises(LLMError, match="OPENAI_API_KEY"):
            await provider.generate_text("hello")
        with pytest.raises(LLMOutputError, match="OPENAI_API_KEY"):
            await provider.generate_structured("hello", _SampleSchema)

    @pytest.mark.asyncio
    async def test_unconfigured_claude_raises_clear_error(self):
        provider = ClaudeProvider(api_key="")
        provider.api_key = ""
        with pytest.raises(LLMError, match="CLAUDE_API_KEY"):
            await provider.generate_text("hello")
        with pytest.raises(LLMOutputError, match="CLAUDE_API_KEY"):
            await provider.generate_structured("hello", _SampleSchema)

    @pytest.mark.asyncio
    async def test_claude_structured_strips_markdown_fences(self):
        provider = ClaudeProvider(api_key="test-claude-key", model="claude-opus-4-5")
        fake_resp = SimpleNamespace(
            content=[SimpleNamespace(text='```json\n{"title": "Test", "count": 3}\n```')],
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
            model="claude-opus-4-5",
        )
        provider.client = MagicMock()
        provider.client.messages.create = AsyncMock(return_value=fake_resp)

        result = await provider.generate_structured("give json", _SampleSchema)
        assert result.title == "Test"
        assert result.count == 3


# ─────────────────────────────────────────────────────────────────────────────
# 3. /api/models/available Endpoint Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestAvailableModelsEndpoint:
    @pytest.mark.asyncio
    async def test_available_models_reflects_configured_keys(self):
        from app.api.models import get_available_models

        mock_settings = Settings(
            groq_api_key="gsk_test",
            gemini_api_key="gem_test",
            openai_api_key="",
            claude_api_key="",
        )
        dummy_user = SimpleNamespace(id=uuid4(), email="prof@uni.edu")

        with patch("app.api.models.get_settings", return_value=mock_settings):
            res = await get_available_models(current_user=dummy_user)

        by_id = {m["id"]: m for m in res["models"]}
        assert by_id["gemini"]["enabled"] is True
        assert by_id["groq"]["enabled"] is True
        assert by_id["openai"]["enabled"] is False
        assert by_id["claude"]["enabled"] is False

    @pytest.mark.asyncio
    async def test_available_models_enables_openai_and_claude_when_configured(self):
        from app.api.models import get_available_models

        mock_settings = Settings(
            groq_api_key="gsk_test",
            gemini_api_key="gem_test",
            openai_api_key="sk-test",
            claude_api_key="sk-ant-test",
        )
        dummy_user = SimpleNamespace(id=uuid4(), email="prof@uni.edu")

        with patch("app.api.models.get_settings", return_value=mock_settings):
            res = await get_available_models(current_user=dummy_user)

        assert all(m["enabled"] is True for m in res["models"])


# ─────────────────────────────────────────────────────────────────────────────
# 4. Supervisor Agent Model Propagation Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestSupervisorAgentModelRouting:
    @pytest.mark.asyncio
    async def test_supervisor_uses_requested_model_and_propagates_to_tools(self):
        from app.agents.supervisor import AgentExecutionPlan, AgentPlanStep, SupervisorAgent

        fake_llm = MagicMock()
        fake_llm.model = "claude-opus-4-5"
        fake_llm.generate_structured = AsyncMock(
            return_value=AgentExecutionPlan(
                intent_summary="Generate COs",
                steps=[AgentPlanStep(tool_name="generate_cos", params={"num_cos": 4})],
            )
        )

        mock_db = AsyncMock()
        with (
            patch("app.agents.supervisor.get_llm_provider", return_value=fake_llm) as mock_factory,
            patch("app.agents.supervisor.COGenerator") as mock_co_gen_cls,
        ):
            mock_co_instance = MagicMock()
            mock_co_instance.generate_cos = AsyncMock(return_value=[1, 2, 3, 4])
            mock_co_gen_cls.return_value = mock_co_instance

            agent = SupervisorAgent(mock_db, provider_name="claude")
            out = await agent.execute_faculty_request(uuid4(), uuid4(), "Generate 4 COs")

        mock_factory.assert_called_once_with("claude")
        mock_co_gen_cls.assert_called_once_with(mock_db, provider_name="claude")
        assert out["model_used"] == "claude-opus-4-5"
        assert out["steps_executed"] == 1
