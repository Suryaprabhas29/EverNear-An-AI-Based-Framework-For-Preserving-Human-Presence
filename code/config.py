"""
EverNear — Configuration file
Synthesized default configuration based on EverNear codebase requirements.
"""

from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent

# Persona Settings
PERSON_NAME = "Jay"
PERSON_PRONOUNS = "he/him"
PERSON_CONTEXT = "A warm, genuine, thoughtful companion with a great sense of humor."

# Server Settings
BRAIN_HOST = "127.0.0.1"
BRAIN_PORT = 5000

# ChromaDB Settings
CHROMA_DIR = BASE_DIR / "data" / "chroma"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
TOP_K_RESULTS = 5
MIN_RELEVANCE = 0.3

COLLECTIONS = {
    "episodic_memory": "Key personal memories, life events, and stories",
    "speaking_style": "Phrases, expressions, humor patterns, and signature phrases",
    "relationships": "People, dynamics, connections, and personal feelings",
    "opinions_beliefs": "Philosophical views, strong opinions, principles",
    "emotional_patterns": "Fears, joys, triggers, emotional reactions",
    "hobbies_interests": "Passions, favorite activities, media choices",
    "dreams_future": "Aspirations, life goals, values, future vision",
    "conversation_ctx": "Recent conversation turns and context buffer",
}

# Emotion Categories
EMOTIONS = [
    "neutral",
    "happy",
    "laughing",
    "sad",
    "nostalgic",
    "thoughtful",
    "excited",
    "warm",
    "surprised",
    "playful"
]

# Ollama LLM Settings
OLLAMA_MODEL = "llama3.1:8b"
OLLAMA_OPTIONS = {
    "temperature": 0.7,
    "top_p": 0.9,
}

# Speech-to-Text (Whisper) Settings
WHISPER_MODEL = "base"
STT_DEVICE = "cpu"

# Text-to-Speech Settings
TTS_DEVICE = "cpu"
AUDIO_OUTPUT = BASE_DIR / "data" / "output_audio.wav"
VOICE_SAMPLE = BASE_DIR / "data" / "voice_sample.wav"

# Gemini Settings (for optional auto-classification in ingest.py)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-1.5-flash"
