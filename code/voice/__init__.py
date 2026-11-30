"""
EverNear Voice Package
Exposes speech-to-text (Whisper) and text-to-speech (Chatterbox) modules.
"""

from .whisper_stt import WhisperSTT
from .chatterbox_tts import ChatterboxTTS

__all__ = [
    "WhisperSTT",
    "ChatterboxTTS",
]
