"""
EverNear — Quick Component Check
Run: python test_components.py
Tests each component in isolation WITHOUT needing main.py running.
Run this BEFORE starting main.py to verify all parts are installed.
"""
 
import sys
import subprocess
from pathlib import Path
 
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
RESET  = "\033[0m"
BOLD   = "\033[1m"
 
sys.path.insert(0, str(Path(__file__).parent))
 
results = []
 
def check(label, fn):
    try:
        msg = fn()
        results.append(("PASS", label, msg))
        print(f"  {GREEN}✓{RESET}  {label}  {YELLOW}{msg}{RESET}")
    except Exception as e:
        results.append(("FAIL", label, str(e)))
        print(f"  {RED}✗{RESET}  {label}  {RED}{str(e)[:80]}{RESET}")
 
 
print(f"\n{BOLD}{CYAN}{'═'*55}{RESET}")
print(f"{BOLD}{CYAN}  EverNear — Component Check{RESET}")
print(f"{BOLD}{CYAN}{'═'*55}{RESET}\n")
 
 
# ── Python packages ────────────────────────────────────────────────────────────
print(f"{BOLD}  Python Packages{RESET}")
 
check("Flask installed",
    lambda: __import__('flask') and "OK")
 
check("Requests installed",
    lambda: __import__('requests') and "OK")
 
check("PyTorch installed",
    lambda: f"torch {__import__('torch').__version__}")
 
check("CUDA available",
    lambda: f"CUDA {'available' if __import__('torch').cuda.is_available() else 'NOT available — using CPU'}")
 
check("Whisper installed",
    lambda: __import__('whisper') and "OK")
 
check("ChromaDB installed",
    lambda: __import__('chromadb') and "OK")
 
check("SoundFile installed",
    lambda: __import__('soundfile') and "OK")
 
check("PyAudio installed",
    lambda: __import__('pyaudio') and "OK" if __import__('importlib').util.find_spec('pyaudio') else (_ for _ in ()).throw(__import__('importlib').import_module('builtins').__builtins__['__import__']('pyaudio')))
 
check("Sentence Transformers installed",
    lambda: __import__('sentence_transformers') and "OK")
 
 
# ── Config ─────────────────────────────────────────────────────────────────────
print(f"\n{BOLD}  Config{RESET}")
 
def check_config():
    from config import PERSON_NAME, BRAIN_HOST, BRAIN_PORT, AUDIO_OUTPUT, TTS_DEVICE
    return f"person={PERSON_NAME}, host={BRAIN_HOST}:{BRAIN_PORT}, tts_device={TTS_DEVICE}"
 
check("config.py loads", check_config)
 
def check_tts_device():
    from config import TTS_DEVICE
    if TTS_DEVICE == "cpu":
        return "cpu ✓ (recommended for VRAM stability)"
    else:
        return f"{TTS_DEVICE} ⚠ (consider cpu to save VRAM)"
 
check("TTS device setting", check_tts_device)
 
def check_audio_path():
    import os
    from config import AUDIO_OUTPUT
    parent = str(Path(AUDIO_OUTPUT).parent)
    exists = os.path.exists(parent)
    return f"{'✓' if exists else '⚠ directory missing'} {AUDIO_OUTPUT}"
 
check("Audio output path", check_audio_path)
 
 
# ── Ollama ─────────────────────────────────────────────────────────────────────
print(f"\n{BOLD}  Ollama{RESET}")
 
def check_ollama_running():
    import requests
    r = requests.get("http://localhost:11434/api/tags", timeout=3)
    models = [m["name"] for m in r.json().get("models", [])]
    return f"running, models: {models[:3]}"
 
check("Ollama server running", check_ollama_running)
 
def check_ollama_model():
    import requests
    from config import OLLAMA_MODEL
    r = requests.get("http://localhost:11434/api/tags", timeout=3)
    models = [m["name"] for m in r.json().get("models", [])]
    found = any(OLLAMA_MODEL in m for m in models)
    if found:
        return f"{OLLAMA_MODEL} found ✓"
    else:
        raise Exception(f"{OLLAMA_MODEL} NOT found. Run: ollama pull {OLLAMA_MODEL}")
 
try:
    from config import OLLAMA_MODEL
    check("Ollama model available", check_ollama_model)
except ImportError:
    check("Ollama model available",
          lambda: (_ for _ in ()).throw(Exception("OLLAMA_MODEL not in config.py")))
 
 
# ── ChromaDB ───────────────────────────────────────────────────────────────────
print(f"\n{BOLD}  Memory (ChromaDB){RESET}")
 
def check_chromadb():
    import chromadb, config
    # Try different variable names
    path = None
    for attr in ["CHROMA_PATH", "CHROMADB_PATH", "CHROMA_DIR", "DB_PATH", "MEMORY_PATH"]:
        if hasattr(config, attr):
            path = getattr(config, attr)
            break
    if path is None:
        # Search config for any path-like string
        for attr in dir(config):
            val = getattr(config, attr)
            if isinstance(val, str) and ("chroma" in val.lower() or "db" in val.lower()):
                path = val
                break
    if path is None:
        raise Exception("No ChromaDB path found in config.py - check variable name")
    client = chromadb.PersistentClient(path=str(path))
    collections = client.list_collections()
    client.close()
    return f"path={path}, {len(collections)} collections"
 
check("ChromaDB accessible", check_chromadb)
 
 
# ── Whisper ────────────────────────────────────────────────────────────────────
print(f"\n{BOLD}  Whisper STT{RESET}")
 
def check_whisper_load():
    import whisper
    from config import WHISPER_MODEL
    # Just check it can load the model
    model = whisper.load_model(WHISPER_MODEL)
    return f"model '{WHISPER_MODEL}' loaded OK"
 
check("Whisper model loads", check_whisper_load)
 
 
# ── Microphone ─────────────────────────────────────────────────────────────────
print(f"\n{BOLD}  Microphone{RESET}")
 
def check_mic():
    try:
        import pyaudio
        pa = pyaudio.PyAudio()
        count = pa.get_device_count()
        default = pa.get_default_input_device_info()
        pa.terminate()
        return f"{count} devices, default: '{default['name'][:30]}'"
    except ImportError:
        # Try sounddevice as fallback
        import sounddevice as sd
        devices = sd.query_devices()
        default = sd.query_devices(kind='input')
        return f"sounddevice OK, default: '{str(default['name'])[:30]}'"
 
check("Microphone accessible", check_mic)
 
 
# ── Docker / ACE ───────────────────────────────────────────────────────────────
print(f"\n{BOLD}  Local ACE (NvAudio2FaceClaire){RESET}")
 
def check_claire_plugin():
    import glob
    ue5_project = "C:/UE_projects/evernear_clean"
    patterns = [
        f"{ue5_project}/Plugins/NvAudio2FaceClaire/**/*.dll",
        f"{ue5_project}/Plugins/NvAudio2FaceClaire/**/*.uplugin",
    ]
    found = []
    for pat in patterns:
        found.extend(glob.glob(pat, recursive=True))
    if found:
        return f"Plugin found — {len(found)} files"
    else:
        raise Exception("NvAudio2FaceClaire plugin not found in UE5 project")
 
check("NvAudio2FaceClaire plugin installed", check_claire_plugin)
 
def check_nv_ace_reference():
    import glob
    ue5_project = "C:/UE_projects/evernear_clean"
    patterns = [
        f"{ue5_project}/Plugins/NV_ACE_Reference/**/*.uplugin",
        f"{ue5_project}/Plugins/NV_ACE_Reference/**/*.dll",
    ]
    found = []
    for pat in patterns:
        found.extend(glob.glob(pat, recursive=True))
    if found:
        return f"NV_ACE_Reference found — {len(found)} files"
    else:
        raise Exception("NV_ACE_Reference plugin not found")
 
check("NV_ACE_Reference plugin installed", check_nv_ace_reference)
 
def check_wav_path():
    import os
    wav = "C:/Users/innat/OneDrive/Desktop/Evernear4060 - new/data/output_audio.wav"
    parent = os.path.dirname(wav)
    if os.path.exists(parent):
        return f"Audio output directory exists ✓"
    else:
        raise Exception(f"Directory missing: {parent}")
 
check("Audio output directory", check_wav_path)
 
 
# ── GPU / VRAM ─────────────────────────────────────────────────────────────────
print(f"\n{BOLD}  GPU & VRAM{RESET}")
 
def check_gpu():
    import torch
    if torch.cuda.is_available():
        name = torch.cuda.get_device_name(0)
        total = torch.cuda.get_device_properties(0).total_memory / 1024**3
        free = (torch.cuda.get_device_properties(0).total_memory -
                torch.cuda.memory_allocated(0)) / 1024**3
        return f"{name} | Total: {total:.1f}GB | Free: {free:.1f}GB"
    else:
        return "No CUDA GPU — running on CPU"
 
check("GPU info", check_gpu)
 
def check_vram_budget():
    import torch
    if torch.cuda.is_available():
        total = torch.cuda.get_device_properties(0).total_memory / 1024**3
        # ACE needs ~3GB, UE5 needs ~2GB, leave 1GB headroom
        if total >= 7:
            return f"{total:.1f}GB total — sufficient for ACE + UE5"
        elif total >= 6:
            return f"{total:.1f}GB total — tight, keep TTS_DEVICE=cpu"
        else:
            raise Exception(f"Only {total:.1f}GB — may struggle with ACE + UE5")
    else:
        return "CPU mode — no VRAM check needed"
 
check("VRAM budget check", check_vram_budget)
 
 
# ── Summary ────────────────────────────────────────────────────────────────────
passed = [r for r in results if r[0] == "PASS"]
failed = [r for r in results if r[0] == "FAIL"]
 
print(f"\n{BOLD}{'═'*55}{RESET}")
print(f"{BOLD}  COMPONENT CHECK SUMMARY{RESET}")
print(f"{'═'*55}")
print(f"  {GREEN}Passed: {len(passed)}/{len(results)}{RESET}")
print(f"  {RED}Failed: {len(failed)}/{len(results)}{RESET}")
 
if failed:
    print(f"\n{RED}  Issues to fix:{RESET}")
    for _, label, msg in failed:
        print(f"  {RED}  • {label}: {msg[:70]}{RESET}")
 
if len(failed) == 0:
    print(f"\n  {GREEN}{BOLD}✓ All components ready — safe to run main.py{RESET}")
else:
    print(f"\n  {YELLOW}{BOLD}⚠ Fix above issues before starting main.py{RESET}")
 
print(f"{'═'*55}\n")

