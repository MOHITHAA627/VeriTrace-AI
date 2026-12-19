import os
from functools import cached_property, lru_cache
from threading import RLock

from dotenv import dotenv_values

from .store import ROOT

DEFAULT = "cross-encoder/nli-deberta-v3-xsmall"


def setting(key, default):
    return os.getenv(key) or dotenv_values(ROOT / ".env", interpolate=False).get(key) or default


def labels(mapping):
    result = {int(k): str(v).strip().lower() for k, v in mapping.items()}
    if set(result) != {0, 1, 2} or set(result.values()) != {"entailment", "neutral", "contradiction"}:
        raise ValueError("NLI model lacks explicit three-way NLI labels")
    return result


class NLI:
    def __init__(self, name):
        self.name = name
        self.cache = {}
        self.lock = RLock()

    @cached_property
    def components(self):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        torch.set_num_threads(min(4, torch.get_num_threads()))
        from pathlib import Path
        from huggingface_hub import snapshot_download
        path = self.name if Path(self.name).is_dir() else snapshot_download(self.name, local_files_only=True)
        tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
        net = AutoModelForSequenceClassification.from_pretrained(
            path, local_files_only=True, use_safetensors=True).eval()
        return tokenizer, net, labels(net.config.id2label)

    def predict(self, pairs):
        import torch
        with self.lock, torch.inference_mode():
            tokenizer, net, mapping = self.components
            if len(self.cache) > 4096:
                self.cache.clear()
            pending = list(dict.fromkeys(p for p in pairs if p not in self.cache))
            for i in range(0, len(pending), 8):
                batch = pending[i:i+8]
                inputs = tokenizer([a for a, b in batch], [b for a, b in batch], padding=True,
                                   truncation=True, max_length=256, return_tensors="pt")
                vectors = net(**inputs).logits.softmax(-1).tolist()
                for pair, scores in zip(batch, vectors):
                    best = max(range(len(scores)), key=scores.__getitem__)
                    self.cache[pair] = dict(label=mapping[best], score=round(scores[best], 6))
            return [self.cache[p] for p in pairs]

    def both(self, pairs):
        outputs = self.predict([p for a, b in pairs for p in ((a, b), (b, a))])
        return [dict(forward=f, reverse=r) for f, r in zip(outputs[::2], outputs[1::2])]


@lru_cache(maxsize=1)
def model(name):
    return NLI(name)
