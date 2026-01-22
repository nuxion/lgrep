"""Search logic for lgrep."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from lgrep.config import Config, get_index_dir
from lgrep.embeddings.base import EmbeddingProvider
from lgrep.processing.file_reader import FileReader
from lgrep.storage.base import SearchResult, VectorStore


@dataclass
class SearchHit:
    """A search result with full context."""

    file_path: str
    start_line: int
    end_line: int
    score: float
    content: str
    context_before: str | None = None
    context_after: str | None = None
    # Multi-repo support fields
    repo_id: str | None = None
    repo_name: str | None = None
    repo_url: str | None = None
    is_agent_file: bool = False

    @property
    def score_percent(self) -> float:
        """Return score as a percentage."""
        return self.score * 100

    @property
    def full_path(self) -> str:
        """Return the full path including repo name if available."""
        if self.repo_name:
            return f"{self.repo_name}/{self.file_path}"
        return self.file_path


class Searcher:
    """Searches the vector store for semantically similar content."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStore,
        config: Config,
        file_reader: FileReader | None = None,
        project_path: Path | None = None,
    ):
        """Initialize the searcher.

        Args:
            embedding_provider: Provider for generating query embeddings.
            vector_store: Store containing indexed embeddings.
            config: Configuration object.
            file_reader: Optional custom file reader.
            project_path: Optional project path for reading files.
        """
        self.embedding_provider = embedding_provider
        self.vector_store = vector_store
        self.config = config
        self.file_reader = file_reader or FileReader()
        self.project_path = project_path or Path.cwd()

    def search(
        self,
        query: str,
        limit: int | None = None,
        min_score: float | None = None,
        file_pattern: str | None = None,
        context_lines: int = 0,
        repo_id: str | None = None,
        agent_files_only: bool = False,
    ) -> list[SearchHit]:
        """Search for content similar to the query.

        Args:
            query: Search query string.
            limit: Maximum number of results (default from config).
            min_score: Minimum similarity score (default from config).
            file_pattern: Optional file path pattern to filter results.
            context_lines: Number of context lines before/after.
            repo_id: Optional repository ID to filter results.
            agent_files_only: If True, only return results from agent files.

        Returns:
            List of SearchHit objects.
        """
        limit = limit or self.config.search.default_limit
        min_score = min_score if min_score is not None else self.config.search.min_score

        query_embedding = self.embedding_provider.embed_query(query)

        filter_metadata = None
        if file_pattern:
            filter_metadata = {"file_path": file_pattern}

        results = self.vector_store.search(
            query_embedding=query_embedding,
            k=limit * 2,
            filter_metadata=filter_metadata,
        )

        hits = []
        seen_files_lines: set[tuple[str | None, str, int, int]] = set()

        for result in results:
            if result.score < min_score:
                continue

            # Extract repo metadata from result
            result_repo_id = result.metadata.get("repo_id")
            result_repo_name = result.metadata.get("repo_name")
            result_repo_url = result.metadata.get("repo_url")
            result_is_agent_file = result.metadata.get("is_agent_file", 0) == 1

            # Filter by repo_id if specified
            if repo_id and result_repo_id != repo_id:
                continue

            # Filter by agent files if requested
            if agent_files_only and not result_is_agent_file:
                continue

            # Include repo_id in dedup key for multi-repo support
            key = (result_repo_id, result.file_path, result.start_line, result.end_line)
            if key in seen_files_lines:
                continue
            seen_files_lines.add(key)

            content = result.content or ""
            context_before = None
            context_after = None

            # For context, we need to resolve the file path
            if context_lines > 0:
                # Try to find the file in the repo's local path
                file_full_path = self._resolve_file_path(
                    result.file_path, result_repo_id
                )
                if file_full_path and file_full_path.exists():
                    before_start = max(1, result.start_line - context_lines)
                    before_end = result.start_line - 1
                    if before_end >= before_start:
                        context_before = self.file_reader.read_lines(
                            file_full_path,
                            before_start,
                            before_end,
                        )

                    after_start = result.end_line + 1
                    after_end = result.end_line + context_lines
                    context_after = self.file_reader.read_lines(
                        file_full_path,
                        after_start,
                        after_end,
                    )

            hits.append(
                SearchHit(
                    file_path=result.file_path,
                    start_line=result.start_line,
                    end_line=result.end_line,
                    score=result.score,
                    content=content,
                    context_before=context_before,
                    context_after=context_after,
                    repo_id=result_repo_id,
                    repo_name=result_repo_name,
                    repo_url=result_repo_url,
                    is_agent_file=result_is_agent_file,
                )
            )

            if len(hits) >= limit:
                break

        return hits

    def _resolve_file_path(
        self, file_path: str, repo_id: str | None
    ) -> Path | None:
        """Resolve a file path to its absolute location.

        Args:
            file_path: Relative file path within a repo.
            repo_id: Optional repository ID.

        Returns:
            Absolute path to the file, or None if not found.
        """
        # If no repo_id, use the project path
        if not repo_id:
            return self.project_path / file_path

        # Try to get the repo's local path from registry
        try:
            from lgrep.repo.registry import RepoRegistry

            registry = RepoRegistry()
            repo = registry.get(repo_id)
            if repo:
                return Path(repo.local_path) / file_path
        except Exception:
            pass

        # Fallback to project path
        return self.project_path / file_path

    def search_files(
        self,
        query: str,
        limit: int | None = None,
        min_score: float | None = None,
    ) -> list[tuple[str, float]]:
        """Search and return unique files sorted by best match score.

        Args:
            query: Search query string.
            limit: Maximum number of files to return.
            min_score: Minimum similarity score.

        Returns:
            List of (file_path, best_score) tuples.
        """
        hits = self.search(query, limit=100, min_score=min_score)

        file_scores: dict[str, float] = {}
        for hit in hits:
            if hit.file_path not in file_scores:
                file_scores[hit.file_path] = hit.score
            else:
                file_scores[hit.file_path] = max(file_scores[hit.file_path], hit.score)

        sorted_files = sorted(file_scores.items(), key=lambda x: x[1], reverse=True)

        if limit:
            sorted_files = sorted_files[:limit]

        return sorted_files


def create_searcher(
    project_path: Path,
    config: Config | None = None,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> Searcher:
    """Factory function to create a searcher.

    Args:
        project_path: Path to the project.
        config: Optional configuration.
        provider: Optional embedding provider override.
        model: Optional model override.
        api_key: Optional API key for API providers.

    Returns:
        Configured Searcher instance.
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

    return Searcher(
        embedding_provider=embedding_provider,
        vector_store=vector_store,
        config=config,
        project_path=project_path,
    )


def create_global_searcher(
    config: Config | None = None,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> Searcher:
    """Factory function to create a searcher for the global multi-repo index.

    Args:
        config: Optional configuration.
        provider: Optional embedding provider override.
        model: Optional model override.
        api_key: Optional API key for API providers.

    Returns:
        Configured Searcher instance using the global index.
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

    return Searcher(
        embedding_provider=embedding_provider,
        vector_store=vector_store,
        config=config,
        project_path=GLOBAL_INDEX_DIR,  # Not used for file resolution in global mode
    )
