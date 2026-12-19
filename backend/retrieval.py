import hashlib
import json
from functools import cached_property
from threading import RLock

from .embeddings import Embedder, MissingIndex, RetrievalError
from .models import Chunk
from .ranking import Hit, Lexical, diverse, fuse


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def search_text(chunk):
    # Keep the original full citation in SQLite. Omit repeated export boilerplate.
    parts = []
    for ref in chunk.references:
        if ref.columns:
            parts.extend(f"{key.replace('_', ' ')} {value}" for key, value in ref.columns.items()
                         if key not in ("notice", "context"))
        elif "json_path" in ref.location:
            parts.append(ref.location["json_path"].rsplit(".", 1)[-1] + " " + ref.excerpt)
        else:
            parts.append(ref.excerpt)
    return chunk.document_type + " " + " ".join(" ".join(parts).split())


class Engine:
    def __init__(self, store, embedder=None):
        self.store = store
        self.encoder = embedder or Embedder()
        self.lock = RLock()
        self.lexical = {}

    @cached_property
    def client(self):
        import chromadb
        from chromadb.config import Settings
        return chromadb.PersistentClient(path=str(self.store.root / ".chroma"),
                                         settings=Settings(anonymized_telemetry=False))

    def collection(self, case):
        name = case.lower() + "-" + digest(self.encoder.name)[:20]
        return self.client.get_or_create_collection(
            name=name, embedding_function=None, metadata={"hnsw:space": "cosine"})

    def snapshot(self, case):
        rows = self.store.page(case, "chunks", limit=-1)["items"]
        chunks = {}
        for row in rows:
            chunk = Chunk.model_validate(row)
            if chunk.case_id != case or not chunk.document_id.startswith(case + "-"):
                raise RetrievalError("Evidence case mismatch")
            chunks[chunk.chunk_id] = chunk
        return chunks

    def prepare(self, case):
        chunks = self.snapshot(case)
        texts = {key: search_text(c) for key, c in chunks.items()}
        signatures = {key: digest(c.model_dump_json() + texts[key]) for key, c in chunks.items()}
        collection = self.collection(case)
        data = collection.get(include=["metadatas"])
        stored = dict(zip(data["ids"], data["metadatas"]))
        changed = [key for key, sig in signatures.items()
                   if stored.get(key, {}).get("signature") != sig]
        stale = sorted(stored.keys() - chunks.keys())
        return chunks, texts, signatures, collection, changed, stale

    def keywords(self, case, texts, signatures, chunks):
        current = self.lexical.get(case)
        if current is None or current[0] != signatures:
            lexical_texts = {}
            for key, chunk in chunks.items():
                paths = " ".join(str(r.location.get("json_path", "")) for r in chunk.references)
                lexical_texts[key] = f"{chunk.document_id} {paths} {texts[key]}"
            self.lexical[case] = signatures, Lexical(lexical_texts)
        return self.lexical[case][1]

    def status(self, case, build=False):
        with self.lock:
            chunks, texts, sigs, col, changed, stale = self.prepare(case)
            added = removed = 0
            if build:
                if stale:
                    col.delete(ids=stale)
                    removed = len(stale)
                if not chunks:
                    self.lexical.pop(case, None)
                    raise MissingIndex("No ingested evidence. Run ingestion first.")
                if changed:
                    vectors = self.encoder.encode([texts[key] for key in changed])
                    metadata = []
                    for key in changed:
                        c = chunks[key]
                        metadata.append(dict(case_id=case, document_id=c.document_id, chunk_id=key,
                                             filename=c.original_filename, signature=sigs[key],
                                             references=json.dumps([r.model_dump() for r in c.references])))
                    col.upsert(ids=changed, embeddings=vectors, metadatas=metadata,
                               documents=[texts[key] for key in changed])
                    added = len(changed)
                self.keywords(case, texts, sigs, chunks)
            count = col.count()
            state = "missing" if not count else "stale" if not build and (changed or stale) else "ready"
            return dict(case_id=case, status=state, indexed=count, evidence=len(chunks),
                        upserted=added, removed=removed, model=self.encoder.name)

    def search(self, case, request):
        with self.lock:
            chunks, texts, sigs, col, changed, stale = self.prepare(case)
            if not chunks or changed or stale:
                raise MissingIndex("Index missing or stale. Ingest evidence and run POST /index.")
            bm, semantic, hybrid = {}, {}, {}
            limit = min(request.candidate_limit, len(chunks))
            if request.mode != "semantic":
                bm = self.keywords(case, texts, sigs, chunks).rank(request.query, limit)
            if request.mode != "bm25":
                result = col.query(query_embeddings=self.encoder.encode([request.query]),
                                   where={"case_id": case}, n_results=limit, include=["distances"])
                semantic = {key: 1 - distance for key, distance in
                            zip(result["ids"][0], result["distances"][0]) if key in chunks}
            if request.mode == "hybrid":
                hybrid = fuse([semantic, bm], request.rrf_k)
            order = diverse(hybrid or semantic or bm, chunks, request.diversity)
            hits = []
            for rank, key in enumerate(order[:request.top_k], 1):
                c = chunks[key]
                hits.append(Hit(case_id=case, document_id=c.document_id, chunk_id=key,
                                filename=c.original_filename, references=c.references, rank=rank,
                                original_excerpt="\n".join(r.excerpt for r in c.references),
                                semantic_similarity=semantic.get(key), bm25_score=bm.get(key),
                                hybrid_score=hybrid.get(key)))
            return hits
