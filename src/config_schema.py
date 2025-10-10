import streamlit as st
from pydantic import BaseModel, ConfigDict, SecretStr


class SettingBaseModel(BaseModel):
    model_config = ConfigDict(use_attribute_docstrings=True, extra="forbid")


class AISettings(SettingBaseModel):
    openai_base_url: str | None = None
    "Base URL for OpenAI-compatible API"
    openai_api_key: SecretStr
    "API key for OpenAI-compatible API"
    openai_model: str = "gpt-5-chat-latest"
    "Model name for OpenAI-compatible API"


class Settings(SettingBaseModel):
    """Settings for the application."""

    ai: AISettings
    "AI settings"

    @classmethod
    def from_streamlit(cls) -> "Settings":
        """Load settings from Streamlit's secrets."""

        ai_settings = st.secrets.ai
        return cls(ai=AISettings.model_validate(ai_settings))
