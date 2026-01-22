"""Abstract base class for vector stores."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass
class SearchResult:
    """A single search result."""

    id: str
    score: float
    metadata: dict[str, Any]
    content: str | None = None

    @property
    def file_path(self) -> str:
        """Get the file path from metadata."""
        return self.metadata.get("file_path", "")

    @property
    def start_line(self) -> int:
        """Get the start line from metadata."""
        return self.metadata.get("start_line", 0)

    @property
    def end_line(self) -> int:
        """Get the end line from metadata."""
        return self.metadata.get("end_line", 0)


class VectorStore(ABC):
    """Abstract interface for vector stores."""

    @abstractmethod
    def add(
        self,
        ids: list[str],
        embeddings: np.ndarray,
        metadata: list[dict[str, Any]],
        documents: list[str] | None = None,
    ) -> None:
        """Add embeddings to the store.

        Args:
            ids: Unique identifiers for each embedding.
            embeddings: numpy array of shape (n, dimension).
            metadata: List of metadata dicts for each embedding.
            documents: Optional list of document texts.
        """
        ...

    @abstractmethod
    def search(
        self,
        query_embedding: np.ndarray,
        k: int = 10,
        filter_metadata: dict[str, Any] | None = None,
    ) -> list[SearchResult]:
        """Search for similar embeddings.

        Args:
            query_embedding: Query embedding of shape (dimension,).
            k: Number of results to return.
            filter_metadata: Optional metadata filter.

        Returns:
            List of SearchResult objects.
        """
        ...

    @abstractmethod
    def delete(self, ids: list[str]) -> None:
        """Delete embeddings by ID.

        Args:
            ids: List of IDs to delete.
        """
        ...

    @abstractmethod
    def count(self) -> int:
        """Return the number of embeddings in the store."""
        ...

    @abstractmethod
    def clear(self) -> None:
        """Clear all embeddings from the store."""
        ...

    def get_by_metadata(
        self,
        key: str,
        value: Any,
    ) -> list[str]:
        """Get IDs by metadata value.

        Args:
            key: Metadata key.
            value: Metadata value to match.

        Returns:
            List of matching IDs.
        """
        raise NotImplementedError("Subclass must implement get_by_metadata")
