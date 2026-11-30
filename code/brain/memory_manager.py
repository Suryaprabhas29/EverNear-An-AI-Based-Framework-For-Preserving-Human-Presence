"""
EverNear — Memory Manager
Handles all ChromaDB operations: setup, upsert, and semantic retrieval.
Includes safe query fallback — never crashes on corrupt/missing index.
"""
 
import uuid
import chromadb
from chromadb.utils import embedding_functions
from typing import Optional
from config import CHROMA_DIR, COLLECTIONS, EMBEDDING_MODEL, TOP_K_RESULTS, MIN_RELEVANCE
 
 
class MemoryManager:
    def __init__(self):
        self.client   = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=EMBEDDING_MODEL
        )
        self._collections = {}
        self._ensure_collections()
 
    def _ensure_collections(self):
        for name, description in COLLECTIONS.items():
            col = self.client.get_or_create_collection(
                name=name,
                embedding_function=self.embed_fn,
                metadata={"description": description}
            )
            self._collections[name] = col
        print(f"[Memory] {len(self._collections)} collections ready.")
 
    def add_memory(self, collection: str, text: str, metadata: Optional[dict] = None):
        if collection not in self._collections:
            raise ValueError(f"Unknown collection: {collection}")
        meta = metadata or {}
        meta["collection"] = collection
        self._collections[collection].add(
            documents=[text],
            metadatas=[meta],
            ids=[str(uuid.uuid4())]
        )
 
    def add_memories_batch(self, collection: str, texts: list[str],
                           metadatas: Optional[list[dict]] = None):
        if collection not in self._collections:
            raise ValueError(f"Unknown collection: {collection}")
        metas = metadatas or [{} for _ in texts]
        for m in metas:
            m["collection"] = collection
        self._collections[collection].add(
            documents=texts,
            metadatas=metas,
            ids=[str(uuid.uuid4()) for _ in texts]
        )
        print(f"[Memory] Added {len(texts)} chunks to '{collection}'")
 
    def retrieve(self, query: str, collections: Optional[list[str]] = None,
                 top_k: int = TOP_K_RESULTS) -> list[dict]:
        """
        Semantic search across collections.
        Safe — never crashes. Returns empty list on index errors.
        """
        target_cols = collections or list(COLLECTIONS.keys())
        results     = []
 
        for col_name in target_cols:
            col = self._collections.get(col_name)
            if not col:
                continue
 
            try:
                count = col.count()
            except Exception:
                count = 0
 
            if count == 0:
                continue
 
            try:
                res = col.query(
                    query_texts=[query],
                    n_results=min(top_k, count),
                    include=["documents", "metadatas", "distances"]
                )
                for doc, meta, dist in zip(
                    res["documents"][0],
                    res["metadatas"][0],
                    res["distances"][0]
                ):
                    similarity = 1 / (1 + dist)
                    if similarity >= MIN_RELEVANCE:
                        results.append({
                            "text":       doc,
                            "collection": col_name,
                            "score":      similarity,
                            "metadata":   meta
                        })
 
            except Exception as e:
                # Index is corrupt — warn but don't crash
                err_str = str(e)
                if "hnsw" in err_str.lower() or "Nothing found on disk" in err_str:
                    print(f"[Memory] WARNING: Index corrupt for '{col_name}'.")
                    print(f"[Memory] Run: python repair_chromadb.py")
                else:
                    print(f"[Memory] Query error in '{col_name}': {e}")
                continue
 
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]
 
    def retrieve_formatted(self, query: str,
                           collections: Optional[list[str]] = None) -> str:
        memories = self.retrieve(query, collections)
        if not memories:
            return "No specific memories found."
        lines = []
        for m in memories:
            label = m["collection"].replace("_", " ").title()
            lines.append(f"[{label}] {m['text']}")
        return "\n".join(lines)
 
    def save_conversation_turn(self, user_msg: str, assistant_response: str):
        text = f"User said: '{user_msg}' | Response: '{assistant_response[:200]}'"
        self.add_memory("conversation_ctx", text, metadata={"type": "conversation_turn"})
 
    def get_collection_stats(self) -> dict:
        stats = {}
        for name, col in self._collections.items():
            try:
                stats[name] = col.count()
            except Exception:
                stats[name] = -1   # -1 = index error
        return stats
 
    def health_check(self) -> dict:
        """
        Returns per-collection status.
        Flags collections with missing/corrupt indexes.
        """
        status = {}
        test_query = ["hello"]
 
        for name, col in self._collections.items():
            try:
                count = col.count()
                if count > 0:
                    col.query(query_texts=test_query, n_results=1)
                status[name] = {"count": count, "index": "ok"}
            except Exception as e:
                status[name] = {"count": -1, "index": "corrupt", "error": str(e)[:80]}
 
        return status
 
    def delete_collection(self, name: str):
        self.client.delete_collection(name)
        col = self.client.get_or_create_collection(
            name=name,
            embedding_function=self.embed_fn,
            metadata={"description": COLLECTIONS.get(name, "")}
        )
        self._collections[name] = col
        print(f"[Memory] Collection '{name}' reset.")

