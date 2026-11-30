"""
EverNear — Main Server
Continuous conversation loop + Flask API for UE5 integration.
 
Key endpoint: GET /ue5/emotion
Returns emotion state + trigger_speech flag.
trigger_speech resets to False immediately after being read by UE5.
"""
 
import threading
import atexit
from flask import Flask, request, jsonify
 
from config import BRAIN_HOST, BRAIN_PORT, PERSON_NAME
from brain.memory_manager import MemoryManager
from brain.ollama_client import OllamaClient
from brain.emotion_tagger import EmotionTagger
from voice.whisper_stt import WhisperSTT
from voice.chatterbox_tts import ChatterboxTTS
 
app = Flask(__name__)
 
# ── Boot all components ────────────────────────────────────────────────────────
print("\n" + "="*50)
print(f"  EverNear — {PERSON_NAME}")
print("="*50 + "\n")
 
memory  = MemoryManager()
brain   = OllamaClient()
emotion = EmotionTagger()
stt     = WhisperSTT()
tts     = ChatterboxTTS()
 
# ── Shared state ───────────────────────────────────────────────────────────────
_is_speaking  = False
_loop_running = False
 
# TASK 1: trigger_speech added — UE5 reads this to fire TriggerSpeech event
_last_emotion = {
    "blend_target":    "Idle_Neutral",
    "emotion":         "neutral",
    "intensity":       0.5,
    "trigger_speech":  False,
    "last_response":   "",
    "last_user_text":  "",
}
 
# Lock prevents race condition between pipeline writing and UE5 polling
_emotion_lock = threading.Lock()
 
print("\n[EverNear] All systems ready.\n")
 
 
# ── Cleanup ────────────────────────────────────────────────────────────────────
def cleanup():
    global _loop_running
    _loop_running = False
    try:
        memory.client.close()
        print("\n[EverNear] Shutdown complete.")
    except Exception:
        pass
 
atexit.register(cleanup)
 
 
# ── Core pipeline ──────────────────────────────────────────────────────────────
def process_and_speak(user_text: str) -> dict:
    """text → memories → Ollama → emotion tag → set trigger → TTS → play"""
    global _is_speaking, _last_emotion
 
    if not user_text.strip():
        return {"error": "Empty input"}
 
    # 1. Retrieve memories
    memories_text = memory.retrieve_formatted(user_text)
    print(f"[Memory] {memories_text[:150]}...")
 
    # 2. Generate response
    response_text = brain.respond(user_text, memories_text)
    print(f"[Brain] {response_text}")
 
    # 3. Tag emotion
    emotion_data = emotion.tag_with_intensity(response_text)
    print(f"[Emotion] {emotion_data['emotion']}")
 
    # 4. TASK 1: Set trigger_speech = True BEFORE TTS plays
    #    UE5 polls /ue5/emotion, sees trigger_speech=True, fires TriggerSpeech
    with _emotion_lock:
        _last_emotion = {
            "blend_target":   emotion_data["blend_target"],
            "emotion":        emotion_data["emotion"],
            "intensity":      emotion_data["intensity"],
            "trigger_speech": True,
            "last_response":  response_text,
            "last_user_text": user_text,
        }
 
    # 5. Play audio (Audio2Face picks up output_audio.wav simultaneously)
    _is_speaking = True
    tts.speak_and_play(response_text)
    _is_speaking = False
 
    # 6. Save turn
    memory.save_conversation_turn(user_text, response_text)
 
    return {
        "text":           response_text,
        "emotion":        emotion_data["emotion"],
        "intensity":      emotion_data["intensity"],
        "blend_target":   emotion_data["blend_target"],
        "user_text":      user_text,
    }
 
 
# ── Continuous conversation loop ───────────────────────────────────────────────
def conversation_loop():
    global _loop_running
    _loop_running = True
    print("[Loop] Started. Speak anytime.\n")
    stt.calibrate()
 
    while _loop_running:
        if _is_speaking:
            continue
        user_text = stt.listen()
        if not user_text:
            continue
        if _is_hallucination(user_text):
            print(f"[STT] Hallucination ignored: '{user_text[:50]}'")
            continue
        process_and_speak(user_text)
 
 
def _is_hallucination(text: str) -> bool:
    words = text.lower().split()
    if len(words) < 4:
        return False
    for word in set(words):
        if len(word) > 2 and words.count(word) > 4:
            return True
    return False
 
 
# ── Flask routes ───────────────────────────────────────────────────────────────
 
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status":             "alive",
        "person":             PERSON_NAME,
        "memory_stats":       memory.get_collection_stats(),
        "conversation_turns": brain.get_history_length(),
        "is_speaking":        _is_speaking,
    })
 
 
@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    if not data or "text" not in data:
        return jsonify({"error": "Missing 'text' field"}), 400
    result = process_and_speak(data["text"])
    return jsonify(result)
 
 
@app.route("/listen", methods=["POST"])
def listen_once():
    user_text = stt.listen()
    if not user_text or _is_hallucination(user_text):
        return jsonify({"error": "No speech detected"}), 400
    result = process_and_speak(user_text)
    return jsonify(result)
 
 
@app.route("/reset", methods=["POST"])
def reset():
    brain.reset_conversation()
    return jsonify({"status": "reset"})
 
 
@app.route("/memory/stats", methods=["GET"])
def memory_stats():
    return jsonify(memory.get_collection_stats())
 
 
@app.route("/ue5/emotion", methods=["GET"])
def ue5_emotion():
    """
    TASK 1: Polled by UE5 every 0.1s via VaRest.
    Returns emotion state + trigger_speech.
    trigger_speech resets to False immediately after being read
    so TriggerSpeech fires exactly once per response — never twice.
    """
    global _last_emotion
 
    with _emotion_lock:
        payload = dict(_last_emotion)
        # Reset immediately after reading
        if _last_emotion["trigger_speech"]:
            _last_emotion["trigger_speech"] = False
 
    return jsonify(payload)
 
 
@app.route("/memory/add", methods=["POST"])
def add_memory():
    data = request.get_json()
    try:
        memory.add_memory(
            collection=data["collection"],
            text=data["text"],
            metadata=data.get("metadata", {})
        )
        return jsonify({"status": "added"})
    except (KeyError, ValueError) as e:
        return jsonify({"error": str(e)}), 400
 
 
# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print(f"[Server] http://{BRAIN_HOST}:{BRAIN_PORT}")
    print(f"[Server] Memory: {memory.get_collection_stats()}")
    print()
    loop_thread = threading.Thread(target=conversation_loop, daemon=True)
    loop_thread.start()
    app.run(host=BRAIN_HOST, port=BRAIN_PORT, debug=False, threaded=True)

