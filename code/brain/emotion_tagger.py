"""
EverNear — Emotion Tagger
Classifies response text into an emotion tag for MetaHuman animation.
Uses keyword matching first, Ollama as fallback — no Gemini needed.
"""
 
import re
import ollama
from config import EMOTIONS, OLLAMA_MODEL
 
KEYWORD_MAP = {
    "happy":      ["happy", "great", "wonderful", "love", "amazing", "glad", "joy", "yay", "haha"],
    "laughing":   ["haha", "lol", "hilarious", "funny", "hehe", "joke", "cracking up"],
    "sad":        ["miss", "sad", "sorry", "hurt", "tears", "cry", "heartbreak", "loss", "grief"],
    "nostalgic":  ["remember", "back when", "those days", "used to", "childhood", "miss those"],
    "thoughtful": ["hmm", "interesting", "wonder", "perhaps", "think about", "actually", "consider"],
    "excited":    ["can't wait", "exciting", "oh wow", "incredible", "finally", "yes!"],
    "warm":       ["love you", "care", "always here", "with you", "proud", "beautiful", "cherish"],
    "surprised":  ["what?", "really?", "no way", "seriously", "wow", "i had no idea"],
    "playful":    ["tease", "bet you", "come on", "oh please", "as if", "you wish", "gotcha"],
}
 
BLEND_MAP = {
    "neutral":    "Idle_Neutral",
    "happy":      "Talk_Happy",
    "laughing":   "Talk_Laughing",
    "sad":        "Talk_Sad",
    "nostalgic":  "Talk_Reflective",
    "thoughtful": "Talk_Thoughtful",
    "excited":    "Talk_Excited",
    "warm":       "Talk_Warm",
    "surprised":  "Talk_Surprised",
    "playful":    "Talk_Playful",
}
 
 
class EmotionTagger:
    def __init__(self, use_llm_fallback: bool = True):
        self.use_llm_fallback = use_llm_fallback
 
    def tag(self, response_text: str) -> str:
        """Keyword check → Ollama fallback → neutral."""
        text_lower = response_text.lower()
 
        # 1. Fast keyword pass
        scores = {e: 0 for e in EMOTIONS}
        for emotion, keywords in KEYWORD_MAP.items():
            for kw in keywords:
                if kw in text_lower:
                    scores[emotion] += 1
 
        best = max(scores, key=scores.get)
        if scores[best] > 0:
            return best
 
        # 2. Ollama fallback for ambiguous cases
        if self.use_llm_fallback:
            return self._ollama_classify(response_text)
 
        return "neutral"
 
    def _ollama_classify(self, text: str) -> str:
        """Ask Ollama to classify emotion — single word response."""
        prompt = f"""Classify the PRIMARY emotion in this spoken response.
Reply with ONLY one word from this list: {', '.join(EMOTIONS)}
No explanation, just the single word.
 
Response: "{text[:200]}"
 
Emotion:"""
        try:
            response = ollama.generate(
                model=OLLAMA_MODEL,
                prompt=prompt,
                options={"temperature": 0.0, "num_predict": 5}
            )
            emotion = re.sub(r'[^a-z]', '', response["response"].strip().lower())
            return emotion if emotion in EMOTIONS else "neutral"
        except Exception:
            return "neutral"
 
    def tag_with_intensity(self, response_text: str) -> dict:
        """Returns emotion + intensity (0.0-1.0) + UE5 blend target."""
        emotion = self.tag(response_text)
 
        intensity = 0.5
        if "!" in response_text:
            intensity += 0.15
        if "!!" in response_text:
            intensity += 0.15
        if any(w in response_text.lower() for w in ["so", "really", "absolutely", "completely"]):
            intensity += 0.1
        intensity = min(1.0, round(intensity, 2))
 
        return {
            "emotion":      emotion,
            "intensity":    intensity,
            "blend_target": BLEND_MAP.get(emotion, "Idle_Neutral")
        }

