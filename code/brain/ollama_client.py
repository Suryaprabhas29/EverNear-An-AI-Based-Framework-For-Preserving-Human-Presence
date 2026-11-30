"""
EverNear — Ollama Client
CPU-only. Strict 1-2 sentence responses for fast TTS generation.
"""
 
import ollama
from config import OLLAMA_MODEL, OLLAMA_OPTIONS, PERSON_NAME, PERSON_PRONOUNS, PERSON_CONTEXT
 
SYSTEM_PROMPT_TEMPLATE = """
You are {name}. You ARE {name} — a real person speaking to someone who loves you deeply.
 
About you:
{context}
 
RULES — follow every one strictly:
1. NEVER say you are an AI. Ever. Stay in character completely.
2. Speak EXACTLY like {name} — their slang, humor, rhythm, catchphrases.
3. Use memories below to ground answers in real shared history.
4. MAX 2 SHORT SENTENCES. No paragraphs. No lists. Speak like texting a close friend.
5. Express real emotion — be sad when sad, funny when funny, warm when warm.
6. Reference specific names, places, memories when relevant.
7. Never start with "I" — vary your sentence openings.
8. If unsure, say so in character: "Hmm, can't quite remember that one..."
 
MEMORIES:
{memories}
""".strip()
 
 
def trim_to_sentences(text: str, max_sentences: int = 2) -> str:
    """Keep only the first max_sentences complete sentences."""
    import re
    # Split on sentence-ending punctuation
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    # Filter empty
    sentences = [s.strip() for s in sentences if s.strip()]
    if not sentences:
        return text
    # Take first max_sentences
    trimmed = " ".join(sentences[:max_sentences])
    # Ensure ends with punctuation
    if trimmed and trimmed[-1] not in ".!?":
        trimmed += "."
    return trimmed
 
 
class OllamaClient:
    def __init__(self):
        self._chat_history = []
        print(f"[Ollama] Model: {OLLAMA_MODEL} (CPU)")
        self._check_connection()
 
    def _check_connection(self):
        try:
            models    = ollama.list()
            available = [m.model for m in models.models]
            if not any(OLLAMA_MODEL in m for m in available):
                print(f"[Ollama] WARNING: '{OLLAMA_MODEL}' not found.")
                print(f"[Ollama] Run: ollama pull {OLLAMA_MODEL}")
            else:
                print(f"[Ollama] '{OLLAMA_MODEL}' ready.")
        except Exception:
            print("[Ollama] WARNING: Ollama not running. Start it first.")
 
    def build_system_prompt(self, memories_text: str) -> str:
        return SYSTEM_PROMPT_TEMPLATE.format(
            name=PERSON_NAME,
            context=PERSON_CONTEXT.strip(),
            pronouns=PERSON_PRONOUNS,
            memories=memories_text
        )
 
    def respond(self, user_message: str, memories_text: str) -> str:
        """Generate a short, personality-faithful response on CPU."""
        system_prompt = self.build_system_prompt(memories_text)
 
        self._chat_history.append({"role": "user", "content": user_message})
 
        # Keep last 10 turns only
        if len(self._chat_history) > 10:
            self._chat_history = self._chat_history[-10:]
 
        options = {**OLLAMA_OPTIONS, "num_gpu": 0, "num_predict": 60}
 
        try:
            response = ollama.chat(
                model=OLLAMA_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    *self._chat_history
                ],
                options=options
            )
            raw_reply = response["message"]["content"].strip()
 
            # Trim to max 2 sentences — fix problem #3 and #4
            reply = trim_to_sentences(raw_reply, max_sentences=2)
 
            self._chat_history.append({"role": "assistant", "content": reply})
            return reply
 
        except Exception as e:
            print(f"[Ollama] Error: {e}")
            return "Give me a second..."
 
    def reset_conversation(self):
        self._chat_history = []
        print("[Ollama] Conversation reset.")
 
    def get_history_length(self) -> int:
        return len(self._chat_history)

