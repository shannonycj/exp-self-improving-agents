"""Foundation-model configuration shared by the experiment workflows."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_deepseek import ChatDeepSeek


ROOT = Path(__file__).resolve().parent
MODEL_ID = "deepseek-v4-flash"
MODEL_TEMPERATURE = 0
load_dotenv(ROOT / "config" / ".env")


def get_model(
    *,
    temperature: float = MODEL_TEMPERATURE,
    max_tokens: int | None = None,
    thinking: bool | None = None,
    json_mode: bool = False,
) -> ChatDeepSeek:
    """Create the fixed foundation model used by all agent experiments."""
    options = {
        "model": MODEL_ID,
        "temperature": temperature,
        "api_key": os.getenv("DEEPSEEK_API_KEY"),
        "base_url": os.getenv("DEEPSEEK_BASE_URL"),
    }
    if max_tokens is not None:
        options["max_tokens"] = max_tokens
    if thinking is not None:
        options["extra_body"] = {
            "thinking": {"type": "enabled" if thinking else "disabled"}
        }
    if json_mode:
        options["model_kwargs"] = {
            "response_format": {"type": "json_object"}
        }
    return ChatDeepSeek(
        **options,
    )
