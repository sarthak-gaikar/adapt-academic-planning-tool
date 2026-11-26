"""
ADAPT — Available Models API
GET /api/models/available — Returns which AI models have API keys configured
"""
from fastapi import APIRouter, Depends
from app.api.deps import get_current_user
from app.config import get_settings
from app.models.user import User

router = APIRouter(prefix="/api/models", tags=["Models"])


@router.get("/available")
async def get_available_models(current_user: User = Depends(get_current_user)):
    settings = get_settings()
    return {
        "models": [
            {
                "id": "gemini",
                "name": "Gemini",
                "subtitle": settings.gemini_model or "2.5 Flash",
                "enabled": bool((settings.gemini_api_key or "").strip()),
            },
            {
                "id": "groq",
                "name": "Grok",
                "subtitle": "Llama 3.3 / OSS-120B",
                "enabled": bool((settings.groq_api_key or "").strip()),
            },
            {
                "id": "openai",
                "name": "ChatGPT",
                "subtitle": settings.openai_model or "GPT-4o",
                "enabled": bool((settings.openai_api_key or "").strip()),
            },
            {
                "id": "claude",
                "name": "Claude",
                "subtitle": settings.claude_model or "claude-opus-4-5",
                "enabled": bool((settings.claude_api_key or "").strip()),
            },
        ]
    }
