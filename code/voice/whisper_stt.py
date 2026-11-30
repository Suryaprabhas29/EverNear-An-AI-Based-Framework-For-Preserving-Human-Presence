"""
EverNear — Whisper STT
CPU-only. Auto-calibrates. Filters hallucinations.
Fixed: proper MAX_DURATION, better silence detection.
"""
 
import whisper
import numpy as np
import sounddevice as sd
import scipy.io.wavfile as wav
import tempfile
import re
import os
from config import WHISPER_MODEL, STT_DEVICE
 
SAMPLE_RATE  = 16000
MAX_DURATION = 15.0   # max 15s recording (was 3s — too short!)
SILENCE_SECS = 1.5    # stop after 1.5s silence
 
# Whisper hallucination patterns
HALLUCINATION_PATTERNS = [
    r'(\b\w+\b)(?:\s+\1){4,}',          # word repeated 5+ times
    r'^(thanks? for watching|subscribe)', # common Whisper artifacts
    r'^\s*\.\s*$',                        # just a period
]
 
 
class WhisperSTT:
    def __init__(self):
        print(f"[STT] Loading Whisper ({WHISPER_MODEL}) on {STT_DEVICE.upper()}...")
        self.model       = whisper.load_model(WHISPER_MODEL, device=STT_DEVICE)
        self.noise_floor = None
        print(f"[STT] Ready.")
 
    def calibrate(self, duration: float = 1.5):
        """Sample ambient noise to set silence threshold."""
        print("[STT] Calibrating mic... (stay quiet)")
        samples = sd.rec(
            int(duration * SAMPLE_RATE),
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32"
        )
        sd.wait()
        ambient = float(np.abs(samples).mean())
        # Threshold = 4x ambient noise, clamped to safe range
        self.noise_floor = max(0.004, min(ambient * 4.0, 0.06))
        print(f"[STT] Noise floor: {self.noise_floor:.4f} (ambient: {ambient:.4f})")
 
    def record_until_silence(self) -> np.ndarray:
        """Record from mic until speech ends."""
        if self.noise_floor is None:
            self.calibrate()
 
        threshold      = self.noise_floor
        silence_blocks = int(SILENCE_SECS * SAMPLE_RATE / 512)
        max_blocks     = int(MAX_DURATION * SAMPLE_RATE / 512)
 
        frames         = []
        silence_count  = 0
        speech_started = False
        total_blocks   = 0
 
        print("[STT] Listening...")
 
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                            dtype="float32", blocksize=512) as stream:
            while total_blocks < max_blocks:
                block, _ = stream.read(512)
                amplitude = float(np.abs(block).mean())
                frames.append(block.copy())
                total_blocks += 1
 
                if amplitude > threshold:
                    speech_started = True
                    silence_count  = 0
                elif speech_started:
                    silence_count += 1
                    if silence_count >= silence_blocks:
                        break
 
        audio    = np.concatenate(frames, axis=0).flatten()
        duration = len(audio) / SAMPLE_RATE
        print(f"[STT] Recorded {duration:.1f}s")
        return audio
 
    def transcribe(self, audio: np.ndarray) -> str:
        """Transcribe numpy audio → clean text."""
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # suppress CPU inference warning
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                tmp_path = f.name
                wav.write(tmp_path, SAMPLE_RATE, (audio * 32767).astype(np.int16))
            try:
                result = self.model.transcribe(
                    tmp_path,
                    language="en",
                    fp16=False,
                    verbose=False,
                    condition_on_previous_text=False,  # reduces hallucinations
                    no_speech_threshold=0.6,           # filter non-speech
                    logprob_threshold=-1.0,
                )
                text = result["text"].strip()
            finally:
                os.unlink(tmp_path)
 
        if not text:
            return ""
 
        # Filter hallucinations
        if self._is_hallucination(text):
            print(f"[STT] Hallucination filtered: '{text[:60]}'")
            return ""
 
        print(f"[STT] Heard: '{text}'")
        return text
 
    def _is_hallucination(self, text: str) -> bool:
        """Detect Whisper noise artifacts."""
        text_lower = text.lower().strip()
        # Too short to be real
        if len(text_lower) < 3:
            return True
        # Check patterns
        for pattern in HALLUCINATION_PATTERNS:
            if re.search(pattern, text_lower):
                return True
        # Word repeated too many times
        words = text_lower.split()
        if len(words) >= 4:
            for word in set(words):
                if len(word) > 2 and words.count(word) > 4:
                    return True
        return False
 
    def listen(self) -> str:
        """Full pipeline: record → transcribe → return text."""
        audio = self.record_until_silence()
        if len(audio) < SAMPLE_RATE * 0.5:
            return ""
        return self.transcribe(audio)
 
    def transcribe_file(self, filepath: str) -> str:
        result = self.model.transcribe(filepath, fp16=False, verbose=False)
        return result["text"].strip()

