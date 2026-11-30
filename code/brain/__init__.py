"""
EverNear Brain Package
Exposes core cognitive, memory, and emotional processing components.
"""

from .memory_manager import MemoryManager
from .ollama_client import OllamaClient
from .emotion_tagger import EmotionTagger

__all__ = [
    "MemoryManager",
    "OllamaClient",
    "EmotionTagger",
]
