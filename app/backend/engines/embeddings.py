"""Multilingual semantic embeddings engine (FastEmbed ONNX CPU + instant TF-IDF fallback)."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.config import CACHE_DIR, settings

logger = logging.getLogger(__name__)


class EmbeddingsEngine:
    """Computes multilingual (PT-BR & EN) semantic similarity and Story Bank RAG retrieval."""

    def __init__(self) -> None:
        self._fastembed_model: Any = None
        self._fastembed_failed: bool = False
        self._active_backend: str = "tfidf"

    @property
    def active_backend(self) -> str:
        return self._active_backend

    def _try_load_fastembed(self) -> Any | None:
        if settings.embedding_provider == "tfidf" or self._fastembed_failed:
            return None
        if self._fastembed_model is not None:
            return self._fastembed_model

        # Only auto-load fastembed if model cache exists or explicitly requested,
        # preventing unexpected blocking network downloads during offline use.
        cache_dir = CACHE_DIR / "fastembed"
        cache_dir.mkdir(parents=True, exist_ok=True)
        has_cached_model = any(cache_dir.iterdir())
        if settings.embedding_provider == "auto" and not has_cached_model:
            # Stay snappy offline until user initializes local models or enables fastembed
            return None

        try:
            from fastembed import TextEmbedding

            self._fastembed_model = TextEmbedding(
                model_name=settings.embedding_model,
                cache_dir=str(cache_dir),
            )
            self._active_backend = f"fastembed:{settings.embedding_model}"
            return self._fastembed_model
        except Exception as exc:
            logger.warning("FastEmbed unavailable, using TF-IDF fallback: %s", exc)
            self._fastembed_failed = True
            self._active_backend = "tfidf"
            return None

    def warmup_fastembed(self) -> dict[str, Any]:
        """Explicitly download & initialize the ONNX multilingual embedding model."""
        cache_dir = CACHE_DIR / "fastembed"
        cache_dir.mkdir(parents=True, exist_ok=True)
        try:
            from fastembed import TextEmbedding

            self._fastembed_failed = False
            self._fastembed_model = TextEmbedding(
                model_name=settings.embedding_model,
                cache_dir=str(cache_dir),
            )
            self._active_backend = f"fastembed:{settings.embedding_model}"
            # Verify with tiny test vector
            vecs = list(self._fastembed_model.embed(["passage: test"]))
            return {
                "ok": True,
                "backend": self._active_backend,
                "dimensions": len(vecs[0]) if vecs else 0,
            }
        except Exception as exc:
            self._fastembed_failed = True
            self._active_backend = "tfidf"
            return {"ok": False, "backend": "tfidf", "error": str(exc)}

    def similarity(self, text_a: str, text_b: str) -> float:
        """Compute semantic similarity in [0.0, 1.0] between two texts (PT-BR / EN)."""
        a = (text_a or "").strip()
        b = (text_b or "").strip()
        if not a or not b:
            return 0.0

        model = self._try_load_fastembed()
        if model is not None:
            try:
                # multilingual-e5 expects query/passage prefixes for best retrieval accuracy
                embeddings = list(model.embed([f"query: {a[:2500]}", f"passage: {b[:2500]}"]))
                va = np.asarray(embeddings[0], dtype=np.float32)
                vb = np.asarray(embeddings[1], dtype=np.float32)
                denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
                if denom == 0.0:
                    return 0.0
                raw = float(np.dot(va, vb) / denom)
                # E5 cosine scores typically cluster in [0.65, 0.95]; calibrate smoothly to [0, 1]
                calibrated = (raw - 0.55) / 0.40
                return float(max(0.0, min(1.0, calibrated)))
            except Exception as exc:
                logger.debug("FastEmbed similarity fallback to TF-IDF: %s", exc)

        return self._tfidf_similarity(a, b)

    def batch_similarity(self, query: str, documents: list[str]) -> list[float]:
        """Score a list of documents against a query in [0.0, 1.0]."""
        q = (query or "").strip()
        if not q or not documents:
            return [0.0 for _ in documents]

        model = self._try_load_fastembed()
        if model is not None:
            try:
                inputs = [f"query: {q[:2000]}"] + [
                    f"passage: {(d or '')[:2000]}" for d in documents
                ]
                vecs = [np.asarray(v, dtype=np.float32) for v in model.embed(inputs)]
                qv = vecs[0]
                qnorm = float(np.linalg.norm(qv)) or 1.0
                scores: list[float] = []
                for dv in vecs[1:]:
                    dnorm = float(np.linalg.norm(dv)) or 1.0
                    raw = float(np.dot(qv, dv) / (qnorm * dnorm))
                    calibrated = (raw - 0.55) / 0.40
                    scores.append(float(max(0.0, min(1.0, calibrated))))
                return scores
            except Exception as exc:
                logger.debug("FastEmbed similarity fallback to TF-IDF: %s", exc)

        return self._tfidf_batch_similarity(q, documents)

    def _tfidf_similarity(self, a: str, b: str) -> float:
        scores = self._tfidf_batch_similarity(a, [b])
        return scores[0] if scores else 0.0

    def _tfidf_batch_similarity(self, query: str, documents: list[str]) -> list[float]:
        """Hybrid word + char_wb TF-IDF for strong multilingual & morphological matching."""
        corpus = [query] + [d or " " for d in documents]
        try:
            word_vec = TfidfVectorizer(
                lowercase=True,
                ngram_range=(1, 2),
                sublinear_tf=True,
                min_df=1,
            )
            w_mat = word_vec.fit_transform(corpus)
            w_sims = cosine_similarity(w_mat[0:1], w_mat[1:])[0]

            char_vec = TfidfVectorizer(
                lowercase=True,
                analyzer="char_wb",
                ngram_range=(3, 5),
                sublinear_tf=True,
                min_df=1,
            )
            c_mat = char_vec.fit_transform(corpus)
            c_sims = cosine_similarity(c_mat[0:1], c_mat[1:])[0]

            # Blend word precision + subword morphological similarity (handles PT/EN cognates!)
            blended = 0.60 * w_sims + 0.40 * c_sims
            # Gently calibrate TF-IDF raw cosine (typically 0.15 - 0.65 for strong matches)
            calibrated = np.clip(blended * 1.55, 0.0, 1.0)
            return [round(float(x), 4) for x in calibrated]
        except ValueError:
            return [0.0 for _ in documents]

    def retrieve_relevant_stories(
        self,
        query: str,
        stories: list[dict[str, Any]],
        top_k: int = 3,
    ) -> list[dict[str, Any]]:
        """Semantic RAG retrieval over the user's STAR Story Bank."""
        if not stories:
            return []
        docs = [
            f"{s.get('title', '')} | {s.get('category', '')} | "
            f"{' '.join(s.get('tags', []))} | {s.get('situation', '')} "
            f"{s.get('task', '')} {s.get('action', '')} {s.get('result', '')} {s.get('metrics', '')}"
            for s in stories
        ]
        scores = self.batch_similarity(query, docs)
        ranked = sorted(
            zip(stories, scores),
            key=lambda pair: pair[1],
            reverse=True,
        )
        results: list[dict[str, Any]] = []
        for story, score in ranked[:top_k]:
            item = dict(story)
            item["relevance_score"] = round(score * 100, 1)
            results.append(item)
        return results


embeddings_engine = EmbeddingsEngine()
