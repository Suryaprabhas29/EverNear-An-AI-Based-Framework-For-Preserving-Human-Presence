# EverNear — AI Digital Memorial & Interactive Avatar Companion

**EverNear** is an interactive, multi-modal AI companion system designed to reconstruct and preserve personal memories, speech styles, and personality. It pairs an offline conversational pipeline (LLM + Vector DB + Speech-to-Text + Voice Synthesis) with a **MetaHuman 3D avatar** running in **Unreal Engine 5 (UE5)** and **NVIDIA Audio2Face (ACE)**.

---

## 🌟 Architecture Overview

```mermaid
flowchart TD
    User(["User Voice / Mic"]) --> STT["Whisper STT (CPU)"]
    STT --> Pipeline["Flask Server (main.py)"]

    subgraph BrainEngine["Brain Engine"]
        Memory["ChromaDB Memory Vector Store"]
        LLM["Ollama Llama 3.1:8b (CPU)"]
        Emotion["Emotion Tagger & Intensity"]
    end

    Pipeline --> Memory
    Pipeline --> LLM
    Pipeline --> Emotion

    Pipeline --> TTS["Chatterbox TTS (Voice Synthesis)"]
    TTS --> AudioOut["output_audio.wav + Speakers"]

    subgraph UnrealEngine["Unreal Engine 5 & ACE"]
        ACE["NVIDIA Audio2Face / Claire Plugin"]
        UE5["UE5 MetaHuman Blueprint"]
        ACE --> UE5
    end

    AudioOut --> ACE
    Pipeline -.->|"Polls /ue5/emotion"| UE5

    subgraph DesktopApp["Desktop App UI"]
        Desktop["PyQt6 Desktop App (app.py)"]
    end

    Desktop -->|"Embeds & Reparents"| UE5
    Desktop -.->|"Polls status & transcripts"| Pipeline
```

### Core Components
1. **Flask Brain Server (`main.py`)**: Runs the central loop, manages state, coordinates retrieval, triggers speech, and exposes REST endpoints for the client and UE5.
2. **Desktop UI (`app.py`)**: A modern dark-themed PyQt6 dashboard featuring a live chat stream, equalizer, emotion aura/orb, session tracking, and a draggable/collapsible floating viewport that embeds the UE5 window directly.
3. **Memory Engine (`brain/memory_manager.py`)**: Multi-collection ChromaDB persistent vector database indexing episodic memories, relationship details, speaking habits, and philosophical beliefs.
4. **LLM Engine (`brain/ollama_client.py`)**: Uses local Ollama (`llama3.1:8b`) with strict prompt engineering and 1–2 sentence constraints to keep conversational latency low.
5. **Emotion Classifier (`brain/emotion_tagger.py`)**: Fast keyword and LLM classification of avatar sentiment, mapping directly to UE5 animation blend targets (`Talk_Happy`, `Talk_Reflective`, `Idle_Neutral`, etc.).
6. **Voice Pipeline (`voice/`)**:
   - `whisper_stt.py`: Ambient-noise calibrated Whisper STT with anti-hallucination filtering.
   - `chatterbox_tts.py`: Few-shot voice cloning generating `output_audio.wav`.
7. **Personality Ingestion & Interview (`personality/`)**:
   - `ingest.py`: Parses, cleans (WhatsApp exports, notes, docs), chunks, and indexes files into ChromaDB.
   - `interview.py`: An interactive CLI interview conducted by Ollama to learn about childhood memories, viewpoints, and vocabulary.

---

## 📋 Prerequisites & System Requirements

### Hardware Recommendations
* **OS**: Windows 10/11 (64-bit)
* **GPU**: NVIDIA RTX GPU (RTX 3060 / 4060 or higher recommended with 8GB+ VRAM for running UE5 + Audio2Face)
* **RAM**: 16 GB+ RAM
* **Microphone & Speakers / Headset**

### Software Requirements
1. **Python**: Python 3.10 or 3.11 (64-bit)
2. **Ollama**: [Download & install Ollama](https://ollama.ai)
   * Pull the target model:
     ```bash
     ollama pull llama3.1:8b
     ```
3. **Unreal Engine 5 (UE5)**:
   * Project configured with MetaHuman avatar (e.g. `evernear_clean`).
   * VaRest plugin installed for polling HTTP endpoints.
   * NVIDIA Audio2Face (ACE) Claire or LocalA2F plugin enabled.
4. **C++ Build Tools / PyAudio**:
   * If PyAudio fails to install via pip, install using `pip install pipwin && pipwin install pyaudio` or download precompiled wheels.

---

## 🛠️ Installation & Setup

### 1. Clone & Set Up Virtual Environment

```bash
cd code
python -m venv venv
venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Personality & Paths
Open [`config.py`](file:///code/config.py) and update the settings:
* `PERSON_NAME`: Name of the individual being remembered.
* `PERSON_CONTEXT`: Short background biography.
* `VOICE_SAMPLE`: Path to a 20–30s clean `.wav` audio recording of the person's voice.
* `GEMINI_API_KEY`: *(Optional)* API key if using Gemini for automatic document categorization.

---

## 🧠 Building the Personality & Memories

Before starting the server, populate the avatar's memory database:

### Option A: Interactive AI Interview
Run the built-in interviewer to answer questions about childhood, hobbies, and relationships:
```bash
python personality/interview.py --all
```
*(You can also run specific topics: `python personality/interview.py --topic relationships`)*

### Option B: Ingest Chat Logs & Documents
Ingest WhatsApp exports or journal files:
```bash
python personality/ingest.py --source data/whatsapp_export.txt --collection episodic_memory
```
Check collection statistics at any time:
```bash
python personality/ingest.py --stats
```

---

## 🚀 Running the System

To run the complete system, start the components in the following sequence:

### Step 1: Start Ollama Server
Ensure the Ollama desktop service is running:
```bash
ollama serve
```

### Step 2: Validate Installation (Pre-flight Check)
Run the automated component test to verify all dependencies and hardware settings:
```bash
python test_components.py
```

### Step 3: Start the EverNear Brain Server
Launch the main backend API and continuous conversation loop:
```bash
python main.py
```
* The server boots on `http://127.0.0.1:5000`.
* The STT microphone loop auto-calibrates to ambient room noise.

### Step 4: Start MetaHuman (Unreal Engine 5)
* Open your UE5 project (e.g., `evernear_clean`) and launch the standalone game or PIE.
* Ensure the game window title matches `UE5_WINDOW_TITLE` in `app.py` (default: `evernear_clean`).
* Ensure the blueprint polls `http://127.0.0.1:5000/ue5/emotion` every 100ms.

### Step 5: Start the Desktop Application
Launch the PyQt6 interface:
```bash
python app.py
```
* The desktop application will automatically detect and embed the UE5 window into its draggable viewport overlay.
* Real-time conversation transcripts, emotional states, and audio waveforms will be displayed.

---

## 🧪 Testing & Diagnostics

EverNear includes a full suite of automated test scripts:

| Test Script | Command | Purpose |
| :--- | :--- | :--- |
| **Component Check** | `python test_components.py` | Tests CUDA, Whisper, PyAudio, ChromaDB, and config validity. |
| **E2E Integration** | `python test_e2e.py` | Tests full end-to-end conversation turn, audio generation, and trigger flags. |
| **System Test Suite**| `python test_system.py` | Runs 34 comprehensive test cases against all backend REST endpoints. |
| **ChromaDB Diagnostic**| `python diagnose_chroma.py`| Inspects raw ChromaDB SQLite queues and table schemas. |

---

## 📁 Project Directory Structure

```text
code/
│
├── config.py                 # Central system configuration
├── main.py                   # Flask server, API endpoints & conversation loop
├── app.py                    # PyQt6 desktop GUI & UE5 window reparenting
├── requirements.txt          # Python dependencies
├── README.md                 # Complete system documentation
│
├── brain/                    # Intelligence & Memory
│   ├── __init__.py
│   ├── emotion_tagger.py     # Sentiment tagging & UE5 blend mappings
│   ├── memory_manager.py     # ChromaDB vector memory store
│   └── ollama_client.py      # Local LLM conversation engine
│
├── voice/                    # Audio Processing
│   ├── __init__.py
│   ├── whisper_stt.py        # Speech-to-text with silence detection
│   └── chatterbox_tts.py     # Few-shot voice cloning & speech synthesis
│
├── personality/              # Data Ingestion & Memory Capture
│   ├── __init__.py
│   ├── ingest.py             # Chat/file parser and chunker
│   └── interview.py          # Interactive AI interview prompt suite
│
├── test_components.py        # Offline dependency & hardware verification
├── test_e2e.py               # End-to-end integration tests
├── test_system.py            # Automated REST API test suite
└── diagnose_chroma.py        # Vector database diagnostic utility
```

---


