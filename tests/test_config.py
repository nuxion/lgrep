"""Tests for configuration management."""

import os
import tempfile
from pathlib import Path

import pytest

from lgrep.config import (
    Config,
    EmbeddingConfig,
    IndexConfig,
    SearchConfig,
    get_index_dir,
    get_cache_dir,
    ensure_dirs,
)


class TestEmbeddingConfig:
    """Tests for EmbeddingConfig."""

    def test_defaults(self):
        """Test default values."""
        config = EmbeddingConfig()
        assert config.provider == "local"
        assert config.model == "all-MiniLM-L6-v2"
        assert config.openai_api_key is None
        assert config.openai_model == "text-embedding-3-small"

    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {
            "provider": "openai",
            "model": "custom-model",
            "openai": {
                "api_key": "test-key",
                "model": "text-embedding-3-large",
            }
        }
        config = EmbeddingConfig.from_dict(data)

        assert config.provider == "openai"
        assert config.model == "custom-model"
        assert config.openai_api_key == "test-key"
        assert config.openai_model == "text-embedding-3-large"

    def test_env_var_expansion(self):
        """Test environment variable expansion."""
        os.environ["TEST_API_KEY"] = "secret-key"
        try:
            data = {
                "openai": {
                    "api_key": "${TEST_API_KEY}",
                }
            }
            config = EmbeddingConfig.from_dict(data)
            assert config.openai_api_key == "secret-key"
        finally:
            del os.environ["TEST_API_KEY"]


class TestIndexConfig:
    """Tests for IndexConfig."""

    def test_defaults(self):
        """Test default values."""
        config = IndexConfig()
        assert config.chunk_size == 512
        assert config.chunk_overlap == 50
        assert "**/*.py" in config.include
        assert "node_modules" in config.exclude

    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {
            "chunk_size": 1024,
            "chunk_overlap": 100,
            "include": ["*.rs"],
            "exclude": ["target"],
        }
        config = IndexConfig.from_dict(data)

        assert config.chunk_size == 1024
        assert config.chunk_overlap == 100
        assert config.include == ["*.rs"]
        assert config.exclude == ["target"]


class TestSearchConfig:
    """Tests for SearchConfig."""

    def test_defaults(self):
        """Test default values."""
        config = SearchConfig()
        assert config.default_limit == 10
        assert config.min_score == 0.5

    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {
            "default_limit": 20,
            "min_score": 0.7,
        }
        config = SearchConfig.from_dict(data)

        assert config.default_limit == 20
        assert config.min_score == 0.7


class TestConfig:
    """Tests for main Config class."""

    def test_defaults(self):
        """Test default configuration."""
        config = Config()
        assert isinstance(config.embedding, EmbeddingConfig)
        assert isinstance(config.index, IndexConfig)
        assert isinstance(config.search, SearchConfig)

    def test_from_dict(self):
        """Test creating from dictionary."""
        data = {
            "embedding": {"provider": "openai"},
            "index": {"chunk_size": 256},
            "search": {"default_limit": 5},
        }
        config = Config.from_dict(data)

        assert config.embedding.provider == "openai"
        assert config.index.chunk_size == 256
        assert config.search.default_limit == 5

    def test_save_and_load(self):
        """Test saving and loading configuration."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / ".lgrep" / "config.toml"

            config = Config()
            config.embedding.provider = "openai"
            config.index.chunk_size = 256
            config.save(config_path)

            assert config_path.exists()

    def test_to_toml(self):
        """Test TOML serialization."""
        config = Config()
        toml_str = config._to_toml()

        assert "[embedding]" in toml_str
        assert "[index]" in toml_str
        assert "[search]" in toml_str
        assert 'provider = "local"' in toml_str


class TestHelperFunctions:
    """Tests for helper functions."""

    def test_get_index_dir(self):
        """Test getting index directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            project_path = Path(tmpdir)
            index_dir = get_index_dir(project_path)

            assert index_dir == project_path / ".lgrep" / "index"

    def test_get_cache_dir(self):
        """Test getting cache directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            project_path = Path(tmpdir)
            cache_dir = get_cache_dir(project_path)

            assert cache_dir == project_path / ".lgrep" / "cache"

    def test_ensure_dirs(self):
        """Test ensuring directories exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            project_path = Path(tmpdir)
            index_dir, cache_dir = ensure_dirs(project_path)

            assert index_dir.exists()
            assert cache_dir.exists()
