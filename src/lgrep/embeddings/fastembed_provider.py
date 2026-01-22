"""FastEmbed embedding provider using ONNX runtime."""

from __future__ import annotations

import numpy as np
from fastembed import TextEmbedding

from lgrep.embeddings.base import EmbeddingProvider


MODEL_DIMENSIONS = {
    "BAAI/bge-small-en-v1.5": 384,
    "BAAI/bge-base-en-v1.5": 768,
    "BAAI/bge-large-en-v1.5": 1024,
    "sentence-transformers/all-MiniLM-L6-v2": 384,
    "nomic-ai/nomic-embed-text-v1.5": 768,
    "snowflake/snowflake-arctic-embed-s": 384,
    "snowflake/snowflake-arctic-embed-m": 768,
}

DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"


class FastEmbedProvider(EmbeddingProvider):
    """FastEmbed embedding provider using ONNX runtime.

    Uses ONNX-optimized models for fast, lightweight embedding generation
    without PyTorch/CUDA dependencies.
    """

    def __init__(self, model_name: str = DEFAULT_MODEL):
        """Initialize the FastEmbed provider.

        Args:
            model_name: Name of the fastembed model to use.
        """
        self.model_name = model_name
        self._model: TextEmbedding | None = None
        self._dimension = MODEL_DIMENSIONS.get(model_name)

    @property
    def model(self) -> TextEmbedding:
        """Lazy load the model."""
        if self._model is None:
            self._model = TextEmbedding(model_name=self.model_name)
        return self._model

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        if self._dimension is None:
            test_embedding = list(self.model.embed(["test"]))[0]
            self._dimension = len(test_embedding)
        return self._dimension

    def embed(self, texts: list[str]) -> np.ndarray:
        """Generate embeddings for a list of texts.

        Args:
            texts: List of text strings to embed.

        Returns:
            numpy array of shape (len(texts), dimension)
        """
        if not texts:
            return np.array([])

        embeddings = list(self.model.embed(texts))
        return np.array(embeddings)

    def embed_query(self, query: str) -> np.ndarray:
        """Generate embedding for a single query.

        Args:
            query: Query string to embed.

        Returns:
            numpy array of shape (dimension,)
        """
        embeddings = list(self.model.embed([query]))
        return np.array(embeddings[0])
