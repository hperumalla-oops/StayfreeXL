"""build_providers(settings): real implementation if its key is set, fake otherwise."""
from __future__ import annotations

from dataclasses import dataclass, field

from app.config import Settings
from app.providers.auth import DemoAuth, SupabaseAuth
from app.providers.base import (
    AuthProvider, LLMProvider, ProviderInfo, SpeakerVerifier, STTProvider, StorageProvider, TTSProvider,
)
from app.providers.fakes import FakeSpeaker, FakeSTT, FakeTTS, RuleBasedLLM
from app.providers.storage import LocalStorage, SupabaseStorage


@dataclass
class Providers:
    stt: STTProvider
    patient_stt: STTProvider
    fallback_stt: STTProvider | None
    tts: TTSProvider
    llm: LLMProvider
    speaker: SpeakerVerifier
    storage: StorageProvider
    auth: AuthProvider
    info: dict[str, ProviderInfo] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)


def build_providers(settings: Settings, catalog_loader) -> Providers:
    fake = settings.fake_only
    info: dict[str, ProviderInfo] = {}
    messages: list[str] = []
    openai_key = "" if fake else settings.key("OPENAI_API_KEY")
    client = None
    if openai_key:
        from app.providers.openai_providers import make_client

        client = make_client(openai_key, settings.OPENAI_TIMEOUT_S)

    # ---- STT
    def make_stt(kind: str, label: str) -> STTProvider:
        kind = (kind or "openai").lower()
        if kind == "indicconformer":
            url = "" if fake else settings.key("INDIC_ASR_URL")
            if url:
                from app.providers.indic import IndicConformerSTT

                return IndicConformerSTT(url, settings.key("INDIC_ASR_TOKEN"), settings.OPENAI_TIMEOUT_S)
            messages.append(f"{label}: INDIC_ASR_URL not set, using OpenAI/demo transcription instead.")
            kind = "openai"
        if kind == "sarvam":
            messages.append(f"{label}: Sarvam STT is not enabled in this build yet; using OpenAI/demo transcription.")
            kind = "openai"
        if client is not None:
            from app.providers.openai_providers import OpenAISTT

            return OpenAISTT(client, settings.OPENAI_STT_MODEL, settings.OPENAI_STT_DETECT_MODEL)
        return FakeSTT()

    stt = make_stt(settings.STT_PROVIDER, "STT")
    patient_stt = make_stt(settings.PATIENT_STT_PROVIDER, "Patient STT")
    if not stt.real:
        messages.append("OpenAI key not set: transcription and prescription extraction are in demo mode.")
    info["stt"] = ProviderInfo(stt.name, stt.real, settings.OPENAI_STT_MODEL if stt.real else "demo transcript")
    info["patient_stt"] = ProviderInfo(patient_stt.name, patient_stt.real)

    # ---- LLM
    llm_model = settings.key("OPENAI_LLM_MODEL")
    if client is not None and llm_model:
        from app.providers.openai_providers import OpenAILLM

        llm: LLMProvider = OpenAILLM(client, llm_model)
        info["llm"] = ProviderInfo("openai", True, llm_model)
    else:
        llm = RuleBasedLLM(catalog_loader)
        if client is not None and not llm_model:
            messages.append("OPENAI_LLM_MODEL not set: model not set, using rule-based prescription extraction.")
            info["llm"] = ProviderInfo("rules", False, "model not set")
        else:
            info["llm"] = ProviderInfo("rules", False, "rule-based extraction (demo mode)")

    # ---- TTS
    tts_kind = settings.TTS_PROVIDER.lower()
    if tts_kind == "openai" and client is not None:
        from app.providers.openai_providers import OpenAITTS

        tts: TTSProvider = OpenAITTS(client, settings.OPENAI_TTS_MODEL, settings.OPENAI_TTS_VOICE)
    else:
        needed = "SARVAM_API_KEY (Sarvam TTS not enabled yet)" if tts_kind == "sarvam" else "OPENAI_API_KEY"
        tts = FakeTTS(f"{needed} not set")
        messages.append(f"{needed} not set: patient audio is unavailable.")
    info["tts"] = ProviderInfo(tts.name, tts.real, settings.OPENAI_TTS_MODEL if tts.real else (tts.unavailable_reason or ""))

    # ---- Speaker verification (no key: real when the ONNX model file exists)
    model_file = settings.speaker_model_file
    if not fake and (model_file.exists() or settings.SPEAKER_MODEL_URL):
        from app.providers.speaker import OnnxSpeakerVerifier

        speaker: SpeakerVerifier = OnnxSpeakerVerifier(model_file, settings.SPEAKER_MODEL_URL,
                                                       settings.SPEAKER_MODEL_SHA256)
    else:
        speaker = FakeSpeaker()
        if not fake:
            messages.append(f"Speaker model not found at {model_file}: speaker labels default to 'unknown'.")
    info["speaker"] = ProviderInfo(speaker.name, speaker.real, speaker.model_name)

    # ---- Storage
    if not fake and settings.supabase_storage_enabled:
        storage: StorageProvider = SupabaseStorage(settings.key("SUPABASE_URL"), settings.key("SUPABASE_SERVICE_ROLE_KEY"))
    else:
        storage = LocalStorage(settings.LOCAL_STORAGE_DIR, settings.APP_SECRET)
        if settings.is_vercel:
            messages.append("Supabase storage not configured on Vercel: files are temporary.")
    info["storage"] = ProviderInfo(storage.name, storage.real, "" if storage.real else settings.LOCAL_STORAGE_DIR)

    # ---- Auth
    if not fake and settings.supabase_auth_enabled:
        auth: AuthProvider = SupabaseAuth(settings.key("SUPABASE_URL"), settings.key("SUPABASE_JWT_SECRET"),
                                          guest=DemoAuth(settings.APP_SECRET) if settings.GUEST_LOGIN else None)
    else:
        auth = DemoAuth(settings.APP_SECRET)
    info["auth"] = ProviderInfo(auth.mode, auth.mode == "supabase")

    return Providers(stt=stt, patient_stt=patient_stt, fallback_stt=None, tts=tts, llm=llm, speaker=speaker,
                     storage=storage, auth=auth, info=info, messages=messages)
