"""ChromaDB vector store implementation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb
import numpy as np
from chromadb.config import Settings

from lgrep.storage.base import SearchResult, VectorStore


class ChromaStore(VectorStore):
    """ChromaDB-based vector store.

    Provides persistent local storage with built-in metadata filtering.
    """

    def __init__(
        self,
        persist_directory: Path | str,
        collection_name: str = "lgrep_index",
    ):
        """Initialize the ChromaDB store.

        Args:
            persist_directory: Directory to persist the database.
            collection_name: Name of the collection.
        """
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)

        self.client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=Settings(anonymized_telemetry=False),
        )
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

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
        if len(ids) == 0:
            return

        sanitized_metadata = []
        for meta in metadata:
            sanitized = {}
            for k, v in meta.items():
                if isinstance(v, (str, int, float, bool)):
                    sanitized[k] = v
                elif v is None:
                    continue
                else:
                    sanitized[k] = str(v)
            sanitized_metadata.append(sanitized)

        kwargs = {
            "ids": ids,
            "embeddings": embeddings.tolist(),
            "metadatas": sanitized_metadata,
        }
        if documents:
            kwargs["documents"] = documents

        self.collection.upsert(**kwargs)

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
        where = None
        if filter_metadata:
            where = {f"${key}": value for key, value in filter_metadata.items()}

        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        search_results = []
        if results["ids"] and results["ids"][0]:
            ids = results["ids"][0]
            distances = results["distances"][0] if results["distances"] else [0] * len(ids)
            metadatas = results["metadatas"][0] if results["metadatas"] else [{}] * len(ids)
            documents = results["documents"][0] if results["documents"] else [None] * len(ids)

            for id_, distance, metadata, document in zip(ids, distances, metadatas, documents):
                score = 1.0 - distance
                search_results.append(
                    SearchResult(
                        id=id_,
                        score=score,
                        metadata=metadata or {},
                        content=document,
                    )
                )

        return search_results

    def delete(self, ids: list[str]) -> None:
        """Delete embeddings by ID.

        Args:
            ids: List of IDs to delete.
        """
        if ids:
            self.collection.delete(ids=ids)

    def count(self) -> int:
        """Return the number of embeddings in the store."""
        return self.collection.count()

    def clear(self) -> None:
        """Clear all embeddings from the store."""
        self.client.delete_collection(self.collection.name)
        self.collection = self.client.get_or_create_collection(
            name=self.collection.name,
            metadata={"hnsw:space": "cosine"},
        )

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
        results = self.collection.get(
            where={key: value},
            include=[],
        )
        return results["ids"] if results["ids"] else []

    def get_files(self) -> set[str]:
        """Get all indexed file paths."""
        results = self.collection.get(include=["metadatas"])
        files = set()
        if results["metadatas"]:
            for meta in results["metadatas"]:
                if meta and "file_path" in meta:
                    files.add(meta["file_path"])
        return files

    def delete_by_file(self, file_path: str) -> int:
        """Delete all chunks for a file.

        Args:
            file_path: Path to the file.

        Returns:
            Number of chunks deleted.
        """
        ids = self.get_by_metadata("file_path", file_path)
        if ids:
            self.delete(ids)
        return len(ids)

    def delete_by_repo(self, repo_id: str) -> int:
        """Delete all chunks for a repository.

        Args:
            repo_id: Repository ID.

        Returns:
            Number of chunks deleted.
        """
        ids = self.get_by_metadata("repo_id", repo_id)
        if ids:
            self.delete(ids)
        return len(ids)

    def get_repos(self) -> set[str]:
        """Get all unique repository IDs in the index."""
        results = self.collection.get(include=["metadatas"])
        repos = set()
        if results["metadatas"]:
            for meta in results["metadatas"]:
                if meta and "repo_id" in meta:
                    repos.add(meta["repo_id"])
        return repos

    def count_by_repo(self, repo_id: str) -> int:
        """Count chunks for a specific repository.

        Args:
            repo_id: Repository ID.

        Returns:
            Number of chunks for the repository.
        """
        results = self.collection.get(
            where={"repo_id": repo_id},
            include=[],
        )
        return len(results["ids"]) if results["ids"] else 0
