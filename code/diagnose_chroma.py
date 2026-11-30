"""
Quick diagnostic — dumps raw contents of embeddings_queue
so we can see exactly what format the data is stored in.
Run: python diagnose_chroma.py
"""
 
import sys
import sqlite3
import json
from pathlib import Path
 
sys.path.insert(0, str(Path(__file__).parent))
from config import CHROMA_DIR
 
db_path = Path(CHROMA_DIR) / "chroma.sqlite3"
conn    = sqlite3.connect(str(db_path))
cur     = conn.cursor()
 
print("=== embeddings_queue (first 5 rows, all columns) ===\n")
cur.execute("SELECT * FROM embeddings_queue LIMIT 5")
rows = cur.fetchall()
cur.execute("PRAGMA table_info(embeddings_queue)")
cols = [r[1] for r in cur.fetchall()]
print(f"Columns: {cols}\n")
 
for row in rows:
    for col, val in zip(cols, row):
        if col == "vector" and val:
            print(f"  {col}: <binary {len(val)} bytes>")
        elif col == "metadata" and val:
            print(f"  {col} (raw): {repr(val[:300])}")
            try:
                parsed = json.loads(val)
                print(f"  {col} (parsed): {json.dumps(parsed, indent=4)[:500]}")
            except Exception as e:
                print(f"  {col} (parse error): {e}")
        else:
            print(f"  {col}: {repr(val)}")
    print("---")
 
print("\n=== embedding_fulltext_search_content (first 5 rows) ===\n")
cur.execute("SELECT * FROM embedding_fulltext_search_content LIMIT 5")
rows = cur.fetchall()
cur.execute("PRAGMA table_info(embedding_fulltext_search_content)")
cols = [r[1] for r in cur.fetchall()]
print(f"Columns: {cols}")
for row in rows:
    print(f"  {dict(zip(cols, row))}")
 
print("\n=== embedding_metadata (first 10 rows) ===\n")
cur.execute("SELECT * FROM embedding_metadata LIMIT 10")
rows = cur.fetchall()
cur.execute("PRAGMA table_info(embedding_metadata)")
cols = [r[1] for r in cur.fetchall()]
print(f"Columns: {cols}")
for row in rows:
    print(f"  {dict(zip(cols, row))}")
 
conn.close()

