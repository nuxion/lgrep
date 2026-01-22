"""Tests for file filtering."""

import tempfile
from pathlib import Path

import pytest

from lgrep.processing.filters import FileFilter, find_project_root, DEFAULT_IGNORE_PATTERNS


class TestFileFilter:
    """Tests for FileFilter class."""

    def test_default_excludes(self):
        """Test that default excludes are applied."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)

            (root / ".git").mkdir()
            (root / ".git" / "config").write_text("test")
            (root / "node_modules").mkdir()
            (root / "node_modules" / "pkg.js").write_text("test")
            (root / "src").mkdir()
            (root / "src" / "main.py").write_text("test")

            filter_ = FileFilter(root_path=root)

            assert not filter_.should_include(root / ".git" / "config")
            assert not filter_.should_include(root / "node_modules" / "pkg.js")
            assert filter_.should_include(root / "src" / "main.py")

    def test_include_patterns(self):
        """Test include pattern filtering."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)

            (root / "main.py").write_text("test")
            (root / "main.js").write_text("test")
            (root / "main.txt").write_text("test")

            filter_ = FileFilter(
                root_path=root,
                include_patterns=["*.py"],
            )

            assert filter_.should_include(root / "main.py")
            assert not filter_.should_include(root / "main.js")
            assert not filter_.should_include(root / "main.txt")

    def test_exclude_patterns(self):
        """Test custom exclude patterns."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)

            (root / "main.py").write_text("test")
            (root / "test.py").write_text("test")
            (root / "build").mkdir()
            (root / "build" / "output.py").write_text("test")

            filter_ = FileFilter(
                root_path=root,
                exclude_patterns=["test.py", "build"],
            )

            assert filter_.should_include(root / "main.py")
            assert not filter_.should_include(root / "test.py")

    def test_iter_files(self):
        """Test iterating over files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)

            (root / "src").mkdir()
            (root / "src" / "main.py").write_text("test")
            (root / "src" / "utils.py").write_text("test")
            (root / ".git").mkdir()
            (root / ".git" / "config").write_text("test")

            filter_ = FileFilter(root_path=root)
            files = list(filter_.iter_files())

            file_names = [f.name for f in files]
            assert "main.py" in file_names
            assert "utils.py" in file_names
            assert "config" not in file_names

    def test_gitignore_respect(self):
        """Test respecting .gitignore."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)

            (root / ".gitignore").write_text("ignored.py\n*.log\n")
            (root / "main.py").write_text("test")
            (root / "ignored.py").write_text("test")
            (root / "debug.log").write_text("test")

            filter_ = FileFilter(root_path=root, respect_gitignore=True)

            assert filter_.should_include(root / "main.py")
            assert not filter_.should_include(root / "ignored.py")
            assert not filter_.should_include(root / "debug.log")


class TestFindProjectRoot:
    """Tests for find_project_root function."""

    def test_git_root(self):
        """Test finding project root with .git."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / ".git").mkdir()
            (root / "src").mkdir()
            (root / "src" / "sub").mkdir()

            found = find_project_root(root / "src" / "sub")
            assert found == root

    def test_pyproject_root(self):
        """Test finding project root with pyproject.toml."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "pyproject.toml").write_text("[project]\nname='test'")
            (root / "src").mkdir()

            found = find_project_root(root / "src")
            assert found == root

    def test_no_markers(self):
        """Test when no project markers are found."""
        with tempfile.TemporaryDirectory() as tmpdir:
            start = Path(tmpdir)
            found = find_project_root(start)
            assert found == start


class TestDefaultIgnorePatterns:
    """Tests for default ignore patterns."""

    def test_common_patterns_present(self):
        """Test that common patterns are in defaults."""
        assert ".git" in DEFAULT_IGNORE_PATTERNS
        assert "node_modules" in DEFAULT_IGNORE_PATTERNS
        assert "__pycache__" in DEFAULT_IGNORE_PATTERNS
        assert ".venv" in DEFAULT_IGNORE_PATTERNS
        assert ".lgrep" in DEFAULT_IGNORE_PATTERNS
