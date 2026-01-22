"""API-based embedding providers (OpenAI, etc.)."""

from __future__ import annotations

import numpy as np

from lgrep.embeddings.base import EmbeddingProvider


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """OpenAI embedding provider.

    Requires the 'openai' optional dependency.
    """

    MODEL_DIMENSIONS = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-ada-002": 1536,
    }

    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-3-small",
        batch_size: int = 100,
    ):
        """Initialize the OpenAI embedding provider.

        Args:
            api_key: OpenAI API key.
            model: Model name to use.
            batch_size: Maximum texts per API call.
        """
        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError(
                "OpenAI provider requires the 'openai' package. "
                "Install with: pip install lgrep[openai]"
            )

        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.batch_size = batch_size
        self._dimension = self.MODEL_DIMENSIONS.get(model, 1536)

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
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

        all_embeddings = []

        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            response = self.client.embeddings.create(
                input=batch,
                model=self.model,
            )
            batch_embeddings = [data.embedding for data in response.data]
            all_embeddings.extend(batch_embeddings)

        return np.array(all_embeddings)

    def embed_query(self, query: str) -> np.ndarray:
        """Generate embedding for a single query.

        Args:
            query: Query string to embed.

        Returns:
            numpy array of shape (dimension,)
        """
        response = self.client.embeddings.create(
            input=query,
            model=self.model,
        )
        return np.array(response.data[0].embedding)


def get_embedding_provider(
    provider: str = "local",
    model: str | None = None,
    api_key: str | None = None,
) -> EmbeddingProvider:
    """Factory function to create embedding providers.

    Args:
        provider: Provider type ("local", "sentence-transformers", or "openai").
        model: Model name (provider-specific).
        api_key: API key for API providers.

    Returns:
        EmbeddingProvider instance.

    Providers:
        - "local" (default): FastEmbed with ONNX runtime (lightweight, no PyTorch)
        - "sentence-transformers": sentence-transformers with PyTorch (optional install)
        - "openai": OpenAI API (requires API key)
    """
    if provider == "local":
        from lgrep.embeddings.fastembed_provider import FastEmbedProvider

        return FastEmbedProvider(model_name=model or "BAAI/bge-small-en-v1.5")

    elif provider == "sentence-transformers":
        try:
            from lgrep.embeddings.local import LocalEmbeddingProvider
        except ImportError:
            raise ImportError(
                "sentence-transformers provider requires the 'sentence-transformers' package. "
                "Install with: pip install lgrep[sentence-transformers]"
            )
        return LocalEmbeddingProvider(model_name=model or "all-MiniLM-L6-v2")

    elif provider == "openai":
        if not api_key:
            raise ValueError("OpenAI provider requires an API key")
        return OpenAIEmbeddingProvider(
            api_key=api_key,
            model=model or "text-embedding-3-small",
        )

    else:
        raise ValueError(f"Unknown embedding provider: {provider}")
