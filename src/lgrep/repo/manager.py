"""Repository manager for cloning, syncing, and indexing."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Callable

from lgrep.repo.registry import (
    AGENT_FILES,
    GLOBAL_INDEX_DIR,
    REPOS_DIR,
    Repository,
    RepoRegistry,
    generate_repo_id,
    normalize_github_url,
    parse_github_url,
)


class RepoManager:
    """Manages repository operations: add, remove, sync, index."""

    def __init__(
        self,
        registry: RepoRegistry | None = None,
        progress_callback: Callable[[str], None] | None = None,
    ) -> None:
        """Initialize the repo manager.

        Args:
            registry: Repository registry (creates new if None).
            progress_callback: Optional callback for progress messages.
        """
        self.registry = registry or RepoRegistry()
        self.progress_callback = progress_callback

    def _log(self, message: str) -> None:
        """Log a progress message."""
        if self.progress_callback:
            self.progress_callback(message)

    def add_github_repo(
        self,
        url: str,
        branch: str = "main",
    ) -> Repository:
        """Add a GitHub repository by cloning it.

        Args:
            url: GitHub URL.
            branch: Branch to clone (default: main).

        Returns:
            The registered Repository.

        Raises:
            ValueError: If URL is invalid or repo already exists.
            RuntimeError: If git clone fails.
        """
        url = normalize_github_url(url)

        # Check if already registered
        existing = self.registry.get_by_url(url)
        if existing:
            raise ValueError(f"Repository already registered: {existing.name}")

        # Parse URL
        owner, repo_name, url_branch = parse_github_url(url)
        if url_branch:
            branch = url_branch

        # Generate ID and clone path
        repo_id = generate_repo_id(url)
        clone_path = REPOS_DIR / repo_id

        # Clone the repository
        self._log(f"Cloning {url} to {clone_path}...")
        if clone_path.exists():
            shutil.rmtree(clone_path)

        result = subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", branch, url, str(clone_path)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Git clone failed: {result.stderr}")

        # Detect agent files
        agent_files = self.detect_agent_files(clone_path)

        # Create and register repository
        repo = Repository(
            id=repo_id,
            name=repo_name,
            source="github",
            github_url=url,
            local_path=str(clone_path),
            branch=branch,
            agent_files=agent_files,
        )

        self.registry.add(repo)
        self._log(f"Registered repository: {repo.name}")

        # Index the repository
        self._log(f"Indexing {repo.name}...")
        stats = self.index_repo(repo)
        self._log(f"Indexed {stats.files_indexed} files, {stats.chunks_created} chunks")

        return repo

    def add_local_repo(
        self,
        path: Path,
        github_url: str | None = None,
        name: str | None = None,
    ) -> Repository:
        """Add a local folder as a repository.

        Args:
            path: Path to the local folder.
            github_url: Optional GitHub URL for reference.
            name: Optional custom name (default: folder name).

        Returns:
            The registered Repository.

        Raises:
            ValueError: If path doesn't exist or repo already exists.
        """
        path = path.resolve()
        if not path.exists():
            raise ValueError(f"Path does not exist: {path}")
        if not path.is_dir():
            raise ValueError(f"Path is not a directory: {path}")

        # Check if already registered by path
        path_str = str(path)
        for repo in self.registry.list_all():
            if repo.local_path == path_str:
                raise ValueError(f"Repository already registered: {repo.name}")

        # Generate ID from path (or URL if provided)
        identifier = github_url if github_url else path_str
        repo_id = generate_repo_id(identifier)

        # Use folder name as default name
        repo_name = name or path.name

        # Normalize GitHub URL if provided
        if github_url:
            github_url = normalize_github_url(github_url)

        # Detect agent files
        agent_files = self.detect_agent_files(path)

        # Detect branch if it's a git repo
        branch = "main"
        git_dir = path / ".git"
        if git_dir.exists():
            result = subprocess.run(
                ["git", "-C", str(path), "branch", "--show-current"],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0 and result.stdout.strip():
                branch = result.stdout.strip()

        # Create and register repository
        repo = Repository(
            id=repo_id,
            name=repo_name,
            source="local",
            github_url=github_url,
            local_path=path_str,
            branch=branch,
            agent_files=agent_files,
        )

        self.registry.add(repo)
        self._log(f"Registered repository: {repo.name}")

        # Index the repository
        self._log(f"Indexing {repo.name}...")
        stats = self.index_repo(repo)
        self._log(f"Indexed {stats.files_indexed} files, {stats.chunks_created} chunks")

        return repo

    def remove_repo(self, id_or_name: str) -> bool:
        """Remove a repository from the registry and index.

        Args:
            id_or_name: Repository ID or name.

        Returns:
            True if removed, False if not found.
        """
        repo = self.registry.get(id_or_name)
        if not repo:
            return False

        # Remove from index
        self._log(f"Removing {repo.name} from index...")
        self._remove_from_index(repo.id)

        # Delete cloned directory if it's a github repo
        if repo.source == "github":
            clone_path = Path(repo.local_path)
            if clone_path.exists() and str(clone_path).startswith(str(REPOS_DIR)):
                self._log(f"Deleting cloned files at {clone_path}...")
                shutil.rmtree(clone_path)

        # Remove from registry
        self.registry.remove(repo.id)
        self._log(f"Removed repository: {repo.name}")
        return True

    def sync_repo(self, id_or_name: str) -> bool:
        """Sync a repository (git pull for remote, re-index for all).

        Args:
            id_or_name: Repository ID or name.

        Returns:
            True if synced, False if not found.
        """
        repo = self.registry.get(id_or_name)
        if not repo:
            return False

        repo_path = Path(repo.local_path)

        # Git pull for github repos
        if repo.source == "github":
            self._log(f"Pulling latest changes for {repo.name}...")
            result = subprocess.run(
                ["git", "-C", str(repo_path), "pull", "--ff-only"],
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                self._log(f"Git pull warning: {result.stderr}")

        # Re-detect agent files
        repo.agent_files = self.detect_agent_files(repo_path)

        # Re-index
        self._log(f"Re-indexing {repo.name}...")
        self._remove_from_index(repo.id)
        stats = self.index_repo(repo)
        self._log(f"Indexed {stats.files_indexed} files, {stats.chunks_created} chunks")

        # Update registry
        repo.update_indexed_time()
        self.registry.update(repo)

        return True

    def index_repo(self, repo: Repository) -> "IndexStats":
        """Index a repository into the global index.

        Only indexes files tracked by git to avoid indexing .venv,
        node_modules, and other untracked files.

        Args:
            repo: Repository to index.

        Returns:
            IndexStats with indexing results.
        """
        from lgrep.core.indexer import IndexStats, create_global_indexer
        from lgrep.processing.filters import is_git_repo

        repo_path = Path(repo.local_path)

        # Prepare repo metadata for chunks
        repo_metadata = {
            "repo_id": repo.id,
            "repo_name": repo.name,
            "repo_url": repo.github_url or "",
        }

        # Create indexer and index
        # Use git_tracked_only if the repo is a git repository
        indexer = create_global_indexer()
        stats = indexer.index_directory(
            directory=repo_path,
            repo_metadata=repo_metadata,
            git_tracked_only=is_git_repo(repo_path),
        )

        # Update last indexed time
        repo.update_indexed_time()
        self.registry.update(repo)

        return stats

    def detect_agent_files(self, repo_path: Path) -> list[str]:
        """Detect agent-relevant files in a repository.

        Only considers git-tracked files if the repo is a git repository.

        Args:
            repo_path: Path to the repository.

        Returns:
            List of relative paths to agent files.
        """
        from lgrep.processing.filters import get_git_tracked_files, is_git_repo

        agent_files = []

        # If it's a git repo, only check tracked files
        if is_git_repo(repo_path):
            tracked_files = get_git_tracked_files(repo_path)
            if tracked_files:
                for file_path in tracked_files:
                    if file_path.name.lower() in AGENT_FILES:
                        try:
                            rel_path = str(file_path.relative_to(repo_path))
                            agent_files.append(rel_path)
                        except ValueError:
                            pass
                return sorted(agent_files)

        # Fallback: scan all files (non-git repos)
        for item in repo_path.rglob("*"):
            if item.is_file() and item.name.lower() in AGENT_FILES:
                try:
                    rel_path = str(item.relative_to(repo_path))
                    agent_files.append(rel_path)
                except ValueError:
                    pass
        return sorted(agent_files)

    def _remove_from_index(self, repo_id: str) -> int:
        """Remove all chunks for a repository from the index.

        Args:
            repo_id: Repository ID.

        Returns:
            Number of chunks removed.
        """
        from lgrep.storage.chroma_store import ChromaStore

        store = ChromaStore(persist_directory=GLOBAL_INDEX_DIR)
        return store.delete_by_repo(repo_id)

    def get_repo_stats(self, repo: Repository) -> dict:
        """Get statistics for a repository from the index.

        Args:
            repo: Repository to get stats for.

        Returns:
            Dict with chunk_count and file_count.
        """
        from lgrep.storage.chroma_store import ChromaStore

        store = ChromaStore(persist_directory=GLOBAL_INDEX_DIR)
        chunk_count = store.count_by_repo(repo.id)

        return {
            "chunk_count": chunk_count,
            "agent_files": repo.agent_files,
            "last_indexed": repo.last_indexed,
        }
