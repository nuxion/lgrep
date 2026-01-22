"""Repository registry for multi-repo support."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import tomllib
except ImportError:
    import tomli as tomllib

import tomli_w


# Global paths
GLOBAL_LGREP_DIR = Path.home() / ".lgrep"
REPOS_FILE = GLOBAL_LGREP_DIR / "repos.toml"
REPOS_DIR = GLOBAL_LGREP_DIR / "repos"
GLOBAL_INDEX_DIR = GLOBAL_LGREP_DIR / "index"

# Agent files to detect (case-insensitive)
AGENT_FILES = {"readme.md", "agents.md", "claude.md"}


@dataclass
class Repository:
    """A registered repository."""

    id: str
    name: str
    source: str  # "github" or "local"
    github_url: str | None
    local_path: str
    branch: str = "main"
    last_indexed: str | None = None
    agent_files: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Repository:
        """Create a Repository from a dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            source=data["source"],
            github_url=data.get("github_url"),
            local_path=data["local_path"],
            branch=data.get("branch", "main"),
            last_indexed=data.get("last_indexed"),
            agent_files=data.get("agent_files", []),
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to a dictionary for TOML serialization."""
        data: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "source": self.source,
            "local_path": self.local_path,
            "branch": self.branch,
        }
        if self.github_url:
            data["github_url"] = self.github_url
        if self.last_indexed:
            data["last_indexed"] = self.last_indexed
        if self.agent_files:
            data["agent_files"] = self.agent_files
        return data

    def update_indexed_time(self) -> None:
        """Update the last_indexed timestamp to now."""
        self.last_indexed = datetime.now().isoformat()


class RepoRegistry:
    """Manages repository registration in ~/.lgrep/repos.toml."""

    def __init__(self) -> None:
        """Initialize the registry."""
        self._repos: dict[str, Repository] = {}
        self._ensure_dirs()
        self.load()

    def _ensure_dirs(self) -> None:
        """Ensure global directories exist."""
        GLOBAL_LGREP_DIR.mkdir(parents=True, exist_ok=True)
        REPOS_DIR.mkdir(parents=True, exist_ok=True)
        GLOBAL_INDEX_DIR.mkdir(parents=True, exist_ok=True)

    def load(self) -> None:
        """Load repositories from the TOML file."""
        self._repos = {}
        if REPOS_FILE.exists():
            with open(REPOS_FILE, "rb") as f:
                data = tomllib.load(f)
            repos_data = data.get("repos", {})
            for repo_id, repo_data in repos_data.items():
                repo_data["id"] = repo_id
                self._repos[repo_id] = Repository.from_dict(repo_data)

    def save(self) -> None:
        """Save repositories to the TOML file."""
        data: dict[str, Any] = {"repos": {}}
        for repo_id, repo in self._repos.items():
            data["repos"][repo_id] = repo.to_dict()
            # Remove id from the nested dict since it's the key
            if "id" in data["repos"][repo_id]:
                del data["repos"][repo_id]["id"]

        with open(REPOS_FILE, "wb") as f:
            tomli_w.dump(data, f)

    def add(self, repo: Repository) -> None:
        """Add a repository to the registry."""
        self._repos[repo.id] = repo
        self.save()

    def remove(self, id_or_name: str) -> bool:
        """Remove a repository by ID or name.

        Returns:
            True if removed, False if not found.
        """
        repo = self.get(id_or_name)
        if repo:
            del self._repos[repo.id]
            self.save()
            return True
        return False

    def get(self, id_or_name: str) -> Repository | None:
        """Get a repository by ID or name."""
        # Try by ID first
        if id_or_name in self._repos:
            return self._repos[id_or_name]
        # Try by name
        for repo in self._repos.values():
            if repo.name == id_or_name:
                return repo
        return None

    def get_by_url(self, url: str) -> Repository | None:
        """Get a repository by GitHub URL."""
        normalized_url = normalize_github_url(url)
        for repo in self._repos.values():
            if repo.github_url and normalize_github_url(repo.github_url) == normalized_url:
                return repo
        return None

    def list_all(self) -> list[Repository]:
        """List all registered repositories."""
        return list(self._repos.values())

    def update(self, repo: Repository) -> None:
        """Update a repository in the registry."""
        if repo.id in self._repos:
            self._repos[repo.id] = repo
            self.save()


def generate_repo_id(identifier: str) -> str:
    """Generate a repository ID from a URL or path.

    Args:
        identifier: GitHub URL or local path.

    Returns:
        8-character hash ID.
    """
    return hashlib.sha256(identifier.encode()).hexdigest()[:8]


def normalize_github_url(url: str) -> str:
    """Normalize a GitHub URL for comparison.

    Removes trailing .git, trailing slashes, and ensures https.
    """
    url = url.strip()
    if url.endswith(".git"):
        url = url[:-4]
    url = url.rstrip("/")
    if url.startswith("git@github.com:"):
        url = "https://github.com/" + url[15:]
    return url


def parse_github_url(url: str) -> tuple[str, str, str | None]:
    """Parse a GitHub URL into components.

    Args:
        url: GitHub URL (https://github.com/owner/repo or git@github.com:owner/repo)

    Returns:
        Tuple of (owner, repo_name, branch) where branch may be None.
    """
    url = normalize_github_url(url)

    # Remove https://github.com/
    if url.startswith("https://github.com/"):
        path = url[19:]
    else:
        raise ValueError(f"Invalid GitHub URL: {url}")

    parts = path.split("/")
    if len(parts) < 2:
        raise ValueError(f"Invalid GitHub URL: {url}")

    owner = parts[0]
    repo_name = parts[1]

    # Check for branch in URL (e.g., /tree/branch-name)
    branch = None
    if len(parts) >= 4 and parts[2] == "tree":
        branch = "/".join(parts[3:])

    return owner, repo_name, branch
