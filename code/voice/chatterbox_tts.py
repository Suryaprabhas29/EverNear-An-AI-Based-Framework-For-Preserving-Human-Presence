"""
EverNear — Chatterbox TTS
GPU synthesis. Limits input to 2 sentences / 40 words max for fast generation.
Fixes: slow TTS from long responses.
"""
 
import re
import torch
import torchaudio
import tempfile
import os
import sounddevice as sd
import soundfile as sf
from pathlib import Path
from config import VOICE_SAMPLE, AUDIO_OUTPUT, TTS_DEVICE
 
MAX_WORDS     = 40    # hard cap — beyond this TTS gets slow
MAX_SENTENCES = 2     # match Ollama's output limit
 
 
def clean_for_speech(text: str) -> str:
    """Remove markdown, symbols, and anything that sounds bad when spoken."""
    text = re.sub(r'\*+', '', text)         # bold/italic
    text = re.sub(r'_+', '', text)          # underscores
    text = re.sub(r'#+\s*', '', text)       # headers
    text = re.sub(r'\[.*?\]\(.*?\)', '', text)  # links
    text = re.sub(r'`+', '', text)          # code
    text = re.sub(r'\s+', ' ', text)        # extra whitespace
    return text.strip()
 
 
def limit_text(text: str) -> str:
    """Trim to MAX_SENTENCES sentences and MAX_WORDS words."""
    # Split into sentences
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    sentences = [s.strip() for s in sentences if s.strip()]
 
    # Take first MAX_SENTENCES
    trimmed = " ".join(sentences[:MAX_SENTENCES])
 
    # Also cap by words
    words = trimmed.split()
    if len(words) > MAX_WORDS:
        # Cut at word boundary, find last sentence end before limit
        trimmed = " ".join(words[:MAX_WORDS])
        # Try to end at a sentence boundary
        for punct in ['. ', '! ', '? ']:
            last = trimmed.rfind(punct)
            if last > len(trimmed) // 2:
                trimmed = trimmed[:last + 1]
                break
        else:
            trimmed = trimmed + "."
 
    return trimmed
 
 
class ChatterboxTTS:
    def __init__(self):
        print(f"[TTS] Loading Chatterbox on {TTS_DEVICE.upper()}...")
        try:
            from chatterbox.tts import ChatterboxTTS as _ChatterboxTTS
            self._tts = _ChatterboxTTS.from_pretrained(device=TTS_DEVICE)
        except ImportError:
            raise ImportError("Run: pip install chatterbox-tts")
 
        if not Path(VOICE_SAMPLE).exists():
            raise FileNotFoundError(
                f"Voice sample not found: {VOICE_SAMPLE}\n"
                "Record 20-30s of clean speech and save it there."
            )
        print(f"[TTS] Ready on {TTS_DEVICE.upper()}.")
 
    def speak(self, text: str, output_path: str = None) -> str:
        """Synthesize text → WAV. Applies word/sentence limits first."""
        text = clean_for_speech(text)
        text = limit_text(text)
 
        if not text:
            return ""
 
        print(f"[TTS] Generating: '{text}'")
        out_path = output_path or str(AUDIO_OUTPUT)
        wav_tensor = self._synth(text)
        torchaudio.save(out_path, wav_tensor, self._tts.sr)
        duration = wav_tensor.shape[-1] / self._tts.sr
        print(f"[TTS] Done: {duration:.1f}s")
        return out_path
 
    def speak_and_play(self, text: str):
        """Synthesize and immediately play through speakers."""
        path = self.speak(text)
        if path:
            self._play(path)
 
    def speak_to_bytes(self, text: str) -> bytes:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tmp = f.name
        try:
            self.speak(text, output_path=tmp)
            with open(tmp, "rb") as f:
                return f.read()
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
 
    def _play(self, filepath: str):
        try:
            data, sr = sf.read(filepath)
            sd.play(data, sr, device=None)
            sd.wait()
        except Exception as e:
            print(f"[TTS] Playback error: {e}")
 
    def _synth(self, text: str) -> torch.Tensor:
        return self._tts.generate(
            text,
            audio_prompt_path=str(VOICE_SAMPLE),
            exaggeration=0.5,
            cfg_weight=0.5,
        )
 
    def get_sample_rate(self) -> int:
        return self._tts.sr

