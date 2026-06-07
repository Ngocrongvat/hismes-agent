"""Embeddings cho semantic search.

Hai backend:
- HashingEmbedder (mặc định, offline, zero-dep): feature hashing trên word + char
  3-gram vào vector cố định chiều, L2-normalize. Không phải neural nhưng nắm được
  độ tương đồng từ vựng/hình thái tốt hơn so khớp chính xác.
- OpenAIEmbedder: gọi {base_url}/embeddings khi có API key (chất lượng ngữ nghĩa cao).

Cosine similarity tính bằng Python thuần.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import urllib.request


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def _tokens(text: str) -> list[str]:
    text = (text or "").lower()
    words = re.findall(r"\w+", text, re.UNICODE)
    grams = []
    for w in words:
        grams.append(w)
        padded = f"#{w}#"
        for i in range(len(padded) - 2):
            grams.append(padded[i:i + 3])
    return grams


class HashingEmbedder:
    name = "hashing"

    def __init__(self, dim: int = 256):
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for tok in _tokens(text):
            h = int.from_bytes(hashlib.md5(tok.encode()).digest()[:4], "big")
            idx = h % self.dim
            sign = 1.0 if (h >> 1) & 1 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec] if norm else vec


class OpenAIEmbedder:
    name = "openai"

    def __init__(self, base_url: str, api_key: str, model: str = "text-embedding-3-small",
                 fallback: "HashingEmbedder | None" = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.fallback = fallback or HashingEmbedder()

    def embed(self, text: str) -> list[float]:
        try:
            body = json.dumps({"model": self.model, "input": text}).encode()
            req = urllib.request.Request(
                f"{self.base_url}/embeddings", data=body,
                headers={"Authorization": f"Bearer {self.api_key}",
                         "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode())
            return data["data"][0]["embedding"]
        except Exception:
            return self.fallback.embed(text)   # không sập nếu API lỗi


def build_embedder(config):
    """config: hermes.config.Config — dùng OpenAI nếu có key, ngược lại Hashing."""
    if getattr(config, "api_key", None):
        return OpenAIEmbedder(base_url=config.base_url, api_key=config.api_key)
    return HashingEmbedder()
