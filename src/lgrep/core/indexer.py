"""Indexing logic for lgrep."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from lgrep.config import Config, get_index_dir
from lgrep.embeddings.base import EmbeddingProvider
from lgrep.processing.chunker import Chunk, TextChunker
from lgrep.processing.file_reader import FileReader
from lgrep.processing.filters import FileFilter
from lgrep.storage.base import VectorStore

# Agent files to detect (case-insensitive)
AGENT_FILES = {"readme.md", "agents.md", "claude.md"}


@dataclass
class IndexStats:
    """Statistics from an indexing operation."""

    files_indexed: int
    chunks_created: int
    files_skipped: int
    files_failed: int
    duration_seconds: float


@dataclass
class FileIndex:
    """Index entry for a single file."""

    file_path: str
    file_hash: str
    chunks: list[Chunk]


class Indexer:
    """Indexes files into a vector store."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStore,
        config: Config,
        file_reader: FileReader | None = None,
        chunker: TextChunker | None = None,
    ):
        """Initialize the indexer.

        Args:
            embedding_provider: Provider for generating embeddings.
            vector_store: Store for persisting embeddings.
            config: Configuration object.
            file_reader: Optional custom file reader.
            chunker: Optional custom chunker.
        """
        self.embedding_provider = embedding_provider
        self.vector_store = vector_store
        self.config = config
        self.file_reader = file_reader or FileReader()
        self.chunker = chunker or TextChunker(
            chunk_size=config.index.chunk_size,
            chunk_overlap=config.index.chunk_overlap,
        )

    def _compute_file_hash(self, content: str) -> str:
        """Compute a hash for file content."""
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def _generate_chunk_id(
        self, file_path: str, chunk_index: int, repo_id: str | None = None
    ) -> str:
        """Generate a unique ID for a chunk.

        Args:
            file_path: Relative file path.
            chunk_index: Index of the chunk within the file.
            repo_id: Optional repository ID for multi-repo support.

        Returns:
            Unique chunk ID.
        """
        if repo_id:
            identifier = f"{repo_id}:{file_path}"
        else:
            identifier = file_path
        path_hash = hashlib.sha256(identifier.encode()).hexdigest()[:8]
        return f"{path_hash}_{chunk_index}"

    def index_file(self, file_path: Path, base_path: Path) -> FileIndex | None:
        """Index a single file.

        Args:
            file_path: Path to the file.
            base_path: Base path for relative paths.

        Returns:
            FileIndex object or None if indexing fails.
        """
        file_content = self.file_reader.read(file_path)
        if file_content is None:
            return None

        chunks = self.chunker.chunk(file_content.content)
        if not chunks:
            return None

        try:
            rel_path = str(file_path.relative_to(base_path))
        except ValueError:
            rel_path = str(file_path)

        file_hash = self._compute_file_hash(file_content.content)

        return FileIndex(
            file_path=rel_path,
            file_hash=file_hash,
            chunks=chunks,
        )

    def index_directory(
        self,
        directory: Path,
        progress_callback: Callable[[str, int, int], None] | None = None,
        batch_size: int = 32,
        repo_metadata: dict[str, Any] | None = None,
        git_tracked_only: bool = False,
    ) -> IndexStats:
        """Index all files in a directory.

        Args:
            directory: Directory to index.
            progress_callback: Optional callback for progress updates.
            batch_size: Number of chunks to embed at once.
            repo_metadata: Optional repository metadata to include in chunks.
                Expected keys: repo_id, repo_name, repo_url
            git_tracked_only: If True, only index files tracked by git.

        Returns:
            IndexStats with indexing statistics.
        """
        start_time = time.time()
        directory = directory.resolve()

        file_filter = FileFilter(
            root_path=directory,
            include_patterns=self.config.index.include,
            exclude_patterns=self.config.index.exclude,
            git_tracked_only=git_tracked_only,
        )

        files = file_filter.get_files()
        files = [f for f in files if self.file_reader.is_supported(f)]

        stats = IndexStats(
            files_indexed=0,
            chunks_created=0,
            files_skipped=0,
            files_failed=0,
            duration_seconds=0,
        )

        all_chunk_ids: list[str] = []
        all_chunk_texts: list[str] = []
        all_chunk_metadata: list[dict] = []

        # Extract repo_id for chunk ID generation
        repo_id = repo_metadata.get("repo_id") if repo_metadata else None

        for i, file_path in enumerate(files):
            if progress_callback:
                progress_callback(str(file_path), i + 1, len(files))

            file_index = self.index_file(file_path, directory)
            if file_index is None:
                stats.files_failed += 1
                continue

            if not file_index.chunks:
                stats.files_skipped += 1
                continue

            self.vector_store.delete_by_file(file_index.file_path)

            # Detect if this is an agent file
            filename_lower = Path(file_index.file_path).name.lower()
            is_agent_file = 1 if filename_lower in AGENT_FILES else 0

            for chunk in file_index.chunks:
                chunk_id = self._generate_chunk_id(
                    file_index.file_path,
                    chunk.chunk_index,
                    repo_id=repo_id,
                )
                all_chunk_ids.append(chunk_id)
                all_chunk_texts.append(chunk.content)

                # Build metadata
                metadata: dict[str, Any] = {
                    "file_path": file_index.file_path,
                    "file_hash": file_index.file_hash,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "chunk_index": chunk.chunk_index,
                }

                # Add repo metadata if provided
                if repo_metadata:
                    metadata["repo_id"] = repo_metadata.get("repo_id", "")
                    metadata["repo_name"] = repo_metadata.get("repo_name", "")
                    metadata["repo_url"] = repo_metadata.get("repo_url", "")
                    metadata["is_agent_file"] = is_agent_file

                all_chunk_metadata.append(metadata)

            stats.files_indexed += 1
            stats.chunks_created += len(file_index.chunks)

        if all_chunk_texts:
            for i in range(0, len(all_chunk_texts), batch_size):
                batch_texts = all_chunk_texts[i : i + batch_size]
                batch_ids = all_chunk_ids[i : i + batch_size]
                batch_metadata = all_chunk_metadata[i : i + batch_size]

                embeddings = self.embedding_provider.embed(batch_texts)
                self.vector_store.add(
                    ids=batch_ids,
                    embeddings=embeddings,
                    metadata=batch_metadata,
                    documents=batch_texts,
                )

        stats.duration_seconds = time.time() - start_time
        return stats

    def reindex_file(self, file_path: Path, base_path: Path) -> bool:
        """Reindex a single file (for incremental updates).

        Args:
            file_path: Path to the file.
            base_path: Base path for relative paths.

        Returns:
            True if successful.
        """
        try:
            rel_path = str(file_path.relative_to(base_path))
        except ValueError:
            rel_path = str(file_path)

        self.vector_store.delete_by_file(rel_path)

        file_index = self.index_file(file_path, base_path)
        if file_index is None:
            return False

        if not file_index.chunks:
            return True

        chunk_ids = []
        chunk_texts = []
        chunk_metadata = []

        for chunk in file_index.chunks:
            chunk_id = self._generate_chunk_id(
                file_index.file_path,
                chunk.chunk_index,
            )
            chunk_ids.append(chunk_id)
            chunk_texts.append(chunk.content)
            chunk_metadata.append({
                "file_path": file_index.file_path,
                "file_hash": file_index.file_hash,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "chunk_index": chunk.chunk_index,
            })

        embeddings = self.embedding_provider.embed(chunk_texts)
        self.vector_store.add(
            ids=chunk_ids,
            embeddings=embeddings,
            metadata=chunk_metadata,
            documents=chunk_texts,
        )

        return True

    def remove_file(self, file_path: Path, base_path: Path) -> int:
        """Remove a file from the index.

        Args:
            file_path: Path to the file.
            base_path: Base path for relative paths.

        Returns:
            Number of chunks removed.
        """
        try:
            rel_path = str(file_path.relative_to(base_path))
        except ValueError:
            rel_path = str(file_path)

        return self.vector_store.delete_by_file(rel_path)


def create_indexer(
    project_path: Path,
    config: Config | None = None,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> Indexer:
    """Factory function to create an indexer.

    Args:
        project_path: Path to the project.
        config: Optional configuration.
        provider: Optional embedding provider override.
        model: Optional model override.
        api_key: Optional API key for API providers.

    Returns:
        Configured Indexer instance.
    """
    from lgrep.embeddings.api import get_embedding_provider
    from lgrep.storage.chroma_store import ChromaStore

    if config is None:
        config = Config.load()

    embedding_provider = get_embedding_provider(
        provider=provider or config.embedding.provider,
        model=model or config.embedding.model,
        api_key=api_key or config.embedding.openai_api_key,
    )

    index_dir = get_index_dir(project_path)
    vector_store = ChromaStore(persist_directory=index_dir)

    return Indexer(
        embedding_provider=embedding_provider,
        vector_store=vector_store,
        config=config,
    )


def create_global_indexer(
    config: Config | None = None,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> Indexer:
    """Factory function to create an indexer for the global multi-repo index.

    Args:
        config: Optional configuration.
        provider: Optional embedding provider override.
        model: Optional model override.
        api_key: Optional API key for API providers.

    Returns:
        Configured Indexer instance using the global index.
    """
    from lgrep.embeddings.api import get_embedding_provider
    from lgrep.repo.registry import GLOBAL_INDEX_DIR
    from lgrep.storage.chroma_store import ChromaStore

    if config is None:
        config = Config.load()

    embedding_provider = get_embedding_provider(
        provider=provider or config.embedding.provider,
        model=model or config.embedding.model,
        api_key=api_key or config.embedding.openai_api_key,
    )

    # Ensure global index directory exists
    GLOBAL_INDEX_DIR.mkdir(parents=True, exist_ok=True)
    vector_store = ChromaStore(persist_directory=GLOBAL_INDEX_DIR)

    return Indexer(
        embedding_provider=embedding_provider,
        vector_store=vector_store,
        config=config,
    )
