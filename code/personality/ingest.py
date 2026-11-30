"""
EverNear — Personality Ingestion Pipeline
Loads chat logs, journals, emails, and text files into ChromaDB.
 
Usage:
    python personality/ingest.py --source data/whatsapp_export.txt --collection episodic_memory
    python personality/ingest.py --source data/journals/ --collection opinions_beliefs
    python personality/ingest.py --auto   # attempts to classify chunks automatically
"""
 
import argparse
import os
import re
import sys
from pathlib import Path
 
sys.path.insert(0, str(Path(__file__).parent.parent))
 
from brain.memory_manager import MemoryManager
import google.generativeai as genai
from config import GEMINI_API_KEY, GEMINI_MODEL, COLLECTIONS
 
genai.configure(api_key=GEMINI_API_KEY)
 
 
CLASSIFIER_PROMPT = """
Given this text chunk from someone's personal writing, classify it into ONE of these categories:
{categories}
 
Text: "{text}"
 
Reply with ONLY the category name, nothing else.
""".strip()
 
CHUNK_SIZE    = 300   # characters per memory chunk
CHUNK_OVERLAP = 50    # overlap between chunks to preserve context
 
 
def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping chunks, breaking at sentence boundaries where possible."""
    if len(text) <= size:
        return [text.strip()] if text.strip() else []
 
    chunks = []
    start  = 0
 
    while start < len(text):
        end = min(start + size, len(text))
 
        # Try to break at a sentence end
        if end < len(text):
            # Look backwards for a sentence boundary
            break_point = text.rfind(". ", start, end)
            if break_point != -1 and break_point > start + size // 2:
                end = break_point + 1
 
        chunk = text[start:end].strip()
        if len(chunk) > 30:   # skip very short fragments
            chunks.append(chunk)
 
        start = end - overlap
 
    return chunks
 
def clean_whatsapp(text: str) -> str:
    """Strip WhatsApp metadata lines and system messages."""
    lines = text.split("\n")
    cleaned = []
    for line in lines:
        # Skip system messages like "Messages and calls are end-to-end encrypted"
        if re.match(r'^\d{1,2}/\d{1,2}/\d{2,4},', line):
            # Extract just the message content (after name: )
            match = re.search(r'- .+?: (.+)$', line)
            if match:
                msg = match.group(1).strip()
                # Skip media/deleted messages
                if msg not in ["<Media omitted>", "This message was deleted", "null"]:
                    if line.split('- ')[1].startswith('Jay:'):  # only your messages
                        cleaned.append(msg)
        elif not re.match(r'^\[', line):  # skip bracketed system lines
            cleaned.append(line)
    return "\n".join(cleaned)
 
 
def classify_chunk(text: str, model) -> str:
    """Use Gemini to automatically classify a chunk into the best collection."""
    categories = "\n".join([f"- {name}: {desc}" for name, desc in COLLECTIONS.items()
                            if name != "conversation_ctx"])
    prompt = CLASSIFIER_PROMPT.format(categories=categories, text=text[:200])
 
    try:
        result = model.generate_content(prompt)
        col = result.text.strip().lower().replace(" ", "_").replace("-", "_")
        return col if col in COLLECTIONS else "episodic_memory"
    except Exception:
        return "episodic_memory"   # safe default
 
 
def ingest_file(filepath: str, collection: str = None, auto_classify: bool = False,
                memory: MemoryManager = None, model = None, source_tag: str = None):
    """Ingest a single text file into ChromaDB."""
 
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        raw = f.read()
 
    # Auto-clean known formats
    filename = Path(filepath).name.lower()
    if "whatsapp" in filename or raw.strip().startswith(("1/", "01/")):
        print(f"  Detected WhatsApp export — cleaning...")
        raw = clean_whatsapp(raw)
 
    chunks = chunk_text(raw)
    print(f"  {len(chunks)} chunks from {filepath}")
 
    # Group by collection for batch insert
    batches: dict[str, list] = {}
 
    for chunk in chunks:
        if auto_classify and model:
            col = classify_chunk(chunk, model)
        else:
            col = collection or "episodic_memory"
 
        if col not in batches:
            batches[col] = []
        batches[col].append(chunk)
 
    # Batch insert
    for col, texts in batches.items():
        meta = [{"source": source_tag or Path(filepath).name, "type": "ingested"}
                for _ in texts]
        memory.add_memories_batch(col, texts, meta)
        print(f"  → {len(texts)} chunks → '{col}'")
 
 
def ingest_directory(dirpath: str, collection: str = None, auto_classify: bool = False,
                     memory: MemoryManager = None, model = None):
    """Ingest all .txt files in a directory."""
    path = Path(dirpath)
    files = list(path.glob("*.txt")) + list(path.glob("*.md"))
    print(f"\nFound {len(files)} files in {dirpath}")
 
    for f in files:
        print(f"\nIngesting: {f.name}")
        ingest_file(str(f), collection=collection, auto_classify=auto_classify,
                    memory=memory, model=model, source_tag=f.name)
 
 
def main():
    parser = argparse.ArgumentParser(description="EverNear personality ingestion")
    parser.add_argument("--source",     help="Path to file or directory")
    parser.add_argument("--collection", help="Target ChromaDB collection name",
                        choices=list(COLLECTIONS.keys()))
    parser.add_argument("--auto",       action="store_true",
                        help="Auto-classify chunks using Gemini (uses API tokens)")
    parser.add_argument("--stats",      action="store_true",
                        help="Print current collection stats and exit")
    args = parser.parse_args()
 
    memory = MemoryManager()
 
    if args.stats:
        stats = memory.get_collection_stats()
        print("\n── EverNear Memory Stats ──")
        for col, count in stats.items():
            bar = "█" * min(count // 5, 40)
            print(f"  {col:<25} {count:>4} chunks  {bar}")
        print()
        return
 
    if not args.source:
        parser.print_help()
        return
 
    model = None
    if args.auto:
        print("[Ingest] Auto-classification mode enabled (uses Gemini API)")
        model = genai.GenerativeModel(
            model_name=GEMINI_MODEL,
            generation_config=genai.GenerationConfig(temperature=0.0, max_output_tokens=20)
        )
 
    source_path = Path(args.source)
    if source_path.is_dir():
        ingest_directory(str(source_path), collection=args.collection,
                         auto_classify=args.auto, memory=memory, model=model)
    elif source_path.is_file():
        print(f"\nIngesting: {source_path.name}")
        ingest_file(str(source_path), collection=args.collection,
                    auto_classify=args.auto, memory=memory, model=model)
    else:
        print(f"ERROR: {args.source} not found.")
        sys.exit(1)
 
    print("\n── Final Stats ──")
    stats = memory.get_collection_stats()
    total = 0
    for col, count in stats.items():
        if count > 0:
            print(f"  {col:<25} {count:>4} chunks")
            total += count
    print(f"  {'TOTAL':<25} {total:>4} chunks")
 
 
if __name__ == "__main__":
    main()

