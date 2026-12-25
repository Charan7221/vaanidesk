"""Provider factory: builds STT / LLM / TTS from settings."""
from __future__ import annotations

from ..config import Settings
from .base import LLMProvider, STTProvider, TTSProvider


def build_stt(s: Settings) -> STTProvider:
    if s.stt_provider == "deepgram":
        from .stt_deepgram import DeepgramSTT

        return DeepgramSTT(s.deepgram_api_key, s.deepgram_model, s.deepgram_language)
    from .stt_sarvam import SarvamSTT

    return SarvamSTT(s.sarvam_api_key, s.sarvam_stt_model)


def build_llm(s: Settings, fallback: bool = True) -> LLMProvider:
    from .llm_openai import OpenAILLM

    backup = build_backup_llm(s) if fallback else None
    # A placeholder lets the server (dashboard, docs) start without a key; calls report the missing key.
    main = OpenAILLM(s.openai_api_key or "missing-key", s.openai_model, s.llm_temperature,
                     base_url=s.openai_base_url or None, max_retry_wait_s=s.llm_max_retry_wait_s,
                     reasoning_effort=s.llm_reasoning_effort or None,
                     max_retries=0 if backup else 3)  # with a backup, switch at once instead of waiting
    if backup is None:
        return main
    from .fallback import FallbackLLM

    return FallbackLLM(main, backup, primary_name=s.openai_model, backup_name=f"cerebras {s.cerebras_model}")


def build_backup_llm(s: Settings) -> LLMProvider | None:
    """The second provider (Cerebras), if LLM_FALLBACK allows it and a key is set."""
    mode = (s.llm_fallback or "auto").lower()
    if mode == "off" or not s.cerebras_api_key or mode not in ("auto", "cerebras"):
        return None
    return build_cerebras_llm(s)


def build_cerebras_llm(s: Settings, temperature: float | None = None) -> LLMProvider:
    from .llm_openai import OpenAILLM

    return OpenAILLM(s.cerebras_api_key, s.cerebras_model,
                     s.llm_temperature if temperature is None else temperature,
                     base_url=s.cerebras_base_url, max_retry_wait_s=s.llm_max_retry_wait_s,
                     reasoning_effort="low")  # gpt-oss: least thinking = fastest reply (dropped if unsupported)


def build_tts(s: Settings) -> TTSProvider:
    from .tts_sarvam import SarvamTTS

    return SarvamTTS(s.sarvam_api_key, s.sarvam_tts_model, s.sarvam_tts_speaker, s.sarvam_tts_pace, s.tts_mode)
