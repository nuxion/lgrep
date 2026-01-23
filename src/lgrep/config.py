"""Configuration management for lgrep."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import tomllib
except ImportError:
    import tomli as tomllib


DEFAULT_CONFIG_FILENAME = "config.toml"
GLOBAL_CONFIG_DIR = Path.home() / ".lgrep"
LOCAL_CONFIG_DIR = ".lgrep"


@dataclass
class EmbeddingConfig:
    """Embedding provider configuration."""

    provider: str = "local"
    model: str = "BAAI/bge-small-en-v1.5"
    openai_api_key: str | None = None
    openai_model: str = "text-embedding-3-small"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EmbeddingConfig:
        openai_config = data.get("openai", {})
        api_key = openai_config.get("api_key")
        if api_key and api_key.startswith("${") and api_key.endswith("}"):
            env_var = api_key[2:-1]
            api_key = os.environ.get(env_var)

        return cls(
            provider=data.get("provider", "local"),
            model=data.get("model", "BAAI/bge-small-en-v1.5"),
            openai_api_key=api_key,
            openai_model=openai_config.get("model", "text-embedding-3-small"),
        )


@dataclass
class IndexConfig:
    """Indexing configuration."""

    chunk_size: int = 512
    chunk_overlap: int = 50
    include: list[str] = field(
        default_factory=lambda: ["**/*.py", "**/*.ts", "**/*.js", "**/*.md", "**/*.txt"]
    )
    exclude: list[str] = field(
        default_factory=lambda: ["node_modules", ".git", "__pycache__", ".venv", "venv"]
    )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IndexConfig:
        default_include = ["**/*.py", "**/*.ts", "**/*.js", "**/*.md", "**/*.txt"]
        default_exclude = ["node_modules", ".git", "__pycache__", ".venv", "venv"]
        return cls(
            chunk_size=data.get("chunk_size", 512),
            chunk_overlap=data.get("chunk_overlap", 50),
            include=data.get("include", default_include),
            exclude=data.get("exclude", default_exclude),
        )


@dataclass
class SearchConfig:
    """Search configuration."""

    default_limit: int = 10
    min_score: float = 0.5

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SearchConfig:
        return cls(
            default_limit=data.get("default_limit", 10),
            min_score=data.get("min_score", 0.5),
        )


@dataclass
class Config:
    """Main configuration container."""

    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    index: IndexConfig = field(default_factory=IndexConfig)
    search: SearchConfig = field(default_factory=SearchConfig)
    index_path: Path | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Config:
        return cls(
            embedding=EmbeddingConfig.from_dict(data.get("embedding", {})),
            index=IndexConfig.from_dict(data.get("index", {})),
            search=SearchConfig.from_dict(data.get("search", {})),
        )

    @classmethod
    def load(cls, path: Path | None = None) -> Config:
        """Load configuration from file.

        Search order:
        1. Explicit path if provided
        2. Local .lgrep/config.toml
        3. Global ~/.lgrep/config.toml
        4. Default configuration
        """
        search_paths = []

        if path:
            search_paths.append(path)

        local_config = Path.cwd() / LOCAL_CONFIG_DIR / DEFAULT_CONFIG_FILENAME
        search_paths.append(local_config)

        global_config = GLOBAL_CONFIG_DIR / DEFAULT_CONFIG_FILENAME
        search_paths.append(global_config)

        for config_path in search_paths:
            if config_path.exists():
                with open(config_path, "rb") as f:
                    data = tomllib.load(f)
                config = cls.from_dict(data)
                config.index_path = config_path.parent
                return config

        return cls()

    def save(self, path: Path | None = None) -> None:
        """Save configuration to file."""
        if path is None:
            path = Path.cwd() / LOCAL_CONFIG_DIR / DEFAULT_CONFIG_FILENAME

        path.parent.mkdir(parents=True, exist_ok=True)

        content = self._to_toml()
        with open(path, "w") as f:
            f.write(content)

    def _to_toml(self) -> str:
        """Convert config to TOML string."""
        lines = [
            "[embedding]",
            f'provider = "{self.embedding.provider}"',
            f'model = "{self.embedding.model}"',
            "",
            "[embedding.openai]",
            'api_key = "${OPENAI_API_KEY}"',
            f'model = "{self.embedding.openai_model}"',
            "",
            "[index]",
            f"chunk_size = {self.index.chunk_size}",
            f"chunk_overlap = {self.index.chunk_overlap}",
            f"include = {self.index.include!r}",
            f"exclude = {self.index.exclude!r}",
            "",
            "[search]",
            f"default_limit = {self.search.default_limit}",
            f"min_score = {self.search.min_score}",
        ]
        return "\n".join(lines) + "\n"


def get_index_dir(project_path: Path | None = None) -> Path:
    """Get the index directory for a project."""
    if project_path:
        return project_path / LOCAL_CONFIG_DIR / "index"
    return Path.cwd() / LOCAL_CONFIG_DIR / "index"


def get_cache_dir(project_path: Path | None = None) -> Path:
    """Get the cache directory for a project."""
    if project_path:
        return project_path / LOCAL_CONFIG_DIR / "cache"
    return Path.cwd() / LOCAL_CONFIG_DIR / "cache"


def get_global_index_dir() -> Path:
    """Get the global index directory for multi-repo search.

    Returns:
        Path to ~/.lgrep/index/
    """
    path = GLOBAL_CONFIG_DIR / "index"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_repos_dir() -> Path:
    """Get the directory for cloned repositories.

    Returns:
        Path to ~/.lgrep/repos/
    """
    path = GLOBAL_CONFIG_DIR / "repos"
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_dirs(project_path: Path | None = None) -> tuple[Path, Path]:
    """Ensure index and cache directories exist."""
    index_dir = get_index_dir(project_path)
    cache_dir = get_cache_dir(project_path)

    index_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    return index_dir, cache_dir
