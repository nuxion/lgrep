"""Embedding providers for lgrep."""

from lgrep.embeddings.base import EmbeddingProvider
from lgrep.embeddings.fastembed_provider import FastEmbedProvider
from lgrep.embeddings.api import get_embedding_provider

__all__ = ["EmbeddingProvider", "FastEmbedProvider", "get_embedding_provider"]
