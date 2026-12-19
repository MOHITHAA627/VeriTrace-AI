import os
from functools import cached_property

import numpy as np

DEFAULT = "sentence-transformers/all-MiniLM-L6-v2"


class RetrievalError(RuntimeError):
    pass


class MissingIndex(RetrievalError):
    pass


class Embedder:
    def __init__(self, name=None):
        self.name = name or os.getenv("VERITRACE_MODEL") or DEFAULT

    @cached_property
    def model(self):
        try:
            from sentence_transformers import SentenceTransformer
            import torch

            torch.set_num_threads(min(4, torch.get_num_threads()))
            try:
                return SentenceTransformer(self.name, device="cpu", local_files_only=True)
            except OSError:
                return SentenceTransformer(self.name, device="cpu")
        except Exception as exc:
            raise RetrievalError(
                f"Cannot initialize {self.name} on CPU. Check the model name, Hugging Face "
                f"download access, offline settings and local cache ({type(exc).__name__})."
            ) from exc

    def encode(self, texts):
        model = self.model
        try:
            vectors = model.encode(texts, batch_size=32, normalize_embeddings=True,
                                   convert_to_numpy=True, show_progress_bar=False)
            width = 384 if self.name == DEFAULT else model.get_sentence_embedding_dimension()
            if vectors.shape != (len(texts), width) or not np.allclose(
                    np.linalg.norm(vectors, axis=1), 1, atol=1e-4):
                raise ValueError("Invalid embedding dimensions or normalization")
            return vectors.tolist()
        except Exception as exc:
            raise RetrievalError(f"Embedding failed for {self.name} ({type(exc).__name__})") from exc
