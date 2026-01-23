"""File filtering utilities with gitignore support."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Iterator

import pathspec


DEFAULT_IGNORE_PATTERNS = [
    ".git",
    ".git/*",
    ".hg",
    ".svn",
    "node_modules",
    "node_modules/*",
    "__pycache__",
    "__pycache__/*",
    "*.pyc",
    ".venv",
    ".venv/*",
    "venv",
    "venv/*",
    ".env",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    "dist",
    "build",
    "*.egg-info",
    ".eggs",
    ".lgrep",
    ".lgrep/*",
    "*.min.js",
    "*.min.css",
    "*.map",
    "*.lock",
    "package-lock.json",
    "yarn.lock",
    "Cargo.lock",
    "poetry.lock",
]


def is_git_repo(path: Path) -> bool:
    """Check if a path is inside a git repository.

    Args:
        path: Path to check.

    Returns:
        True if the path is in a git repository.
    """
    git_dir = path / ".git"
    return git_dir.exists() and git_dir.is_dir()


def get_git_tracked_files(root_path: Path) -> set[Path] | None:
    """Get all files tracked by git in a repository.

    Args:
        root_path: Root path of the git repository.

    Returns:
        Set of absolute paths to tracked files, or None if not a git repo or error.
    """
    if not is_git_repo(root_path):
        return None

    try:
        result = subprocess.run(
            ["git", "-C", str(root_path), "ls-files", "-z"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            return None

        # Split by null character and filter empty strings
        files = result.stdout.split("\0")
        tracked = set()
        for f in files:
            if f:  # Skip empty strings
                tracked.add((root_path / f).resolve())
        return tracked

    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


class FileFilter:
    """Filter files based on patterns and gitignore rules."""

    def __init__(
        self,
        root_path: Path,
        include_patterns: list[str] | None = None,
        exclude_patterns: list[str] | None = None,
        respect_gitignore: bool = True,
        git_tracked_only: bool = False,
    ):
        """Initialize the file filter.

        Args:
            root_path: Root directory for filtering.
            include_patterns: Glob patterns for files to include.
            exclude_patterns: Glob patterns for files to exclude.
            respect_gitignore: Whether to respect .gitignore files.
            git_tracked_only: If True, only include files tracked by git.
        """
        self.root_path = root_path.resolve()
        self.include_patterns = include_patterns
        self.exclude_patterns = exclude_patterns or []
        self.respect_gitignore = respect_gitignore
        self.git_tracked_only = git_tracked_only

        self._include_spec: pathspec.PathSpec | None = None
        self._exclude_spec: pathspec.PathSpec | None = None
        self._gitignore_spec: pathspec.PathSpec | None = None
        self._git_tracked_files: set[Path] | None = None

        self._compile_patterns()

        # Load git tracked files if requested
        if self.git_tracked_only:
            self._git_tracked_files = get_git_tracked_files(self.root_path)

    def _compile_patterns(self) -> None:
        """Compile glob patterns into pathspec objects."""
        if self.include_patterns:
            self._include_spec = pathspec.PathSpec.from_lines(
                pathspec.patterns.GitWildMatchPattern,
                self.include_patterns,
            )

        all_excludes = DEFAULT_IGNORE_PATTERNS + self.exclude_patterns
        self._exclude_spec = pathspec.PathSpec.from_lines(
            pathspec.patterns.GitWildMatchPattern,
            all_excludes,
        )

        if self.respect_gitignore:
            gitignore_path = self.root_path / ".gitignore"
            if gitignore_path.exists():
                with open(gitignore_path) as f:
                    gitignore_patterns = f.read().splitlines()
                self._gitignore_spec = pathspec.PathSpec.from_lines(
                    pathspec.patterns.GitWildMatchPattern,
                    gitignore_patterns,
                )

    def should_include(self, path: Path) -> bool:
        """Check if a file should be included.

        Args:
            path: Path to check.

        Returns:
            True if the file should be included.
        """
        resolved_path = path.resolve()

        try:
            rel_path = resolved_path.relative_to(self.root_path)
        except ValueError:
            return False

        # If git_tracked_only is enabled and we have tracked files, check against them
        if self.git_tracked_only and self._git_tracked_files is not None:
            if resolved_path not in self._git_tracked_files:
                return False

        rel_str = str(rel_path)

        if self._exclude_spec and self._exclude_spec.match_file(rel_str):
            return False

        if self._gitignore_spec and self._gitignore_spec.match_file(rel_str):
            return False

        if self._include_spec:
            return self._include_spec.match_file(rel_str)

        return True

    def iter_files(self) -> Iterator[Path]:
        """Iterate over all files that pass the filter.

        Yields:
            Path objects for matching files.
        """
        for path in self.root_path.rglob("*"):
            if path.is_file() and self.should_include(path):
                yield path

    def get_files(self) -> list[Path]:
        """Get all files that pass the filter.

        Returns:
            List of Path objects for matching files.
        """
        return list(self.iter_files())


def find_project_root(start_path: Path | None = None) -> Path:
    """Find the project root directory.

    Looks for common project markers like .git, pyproject.toml, etc.

    Args:
        start_path: Starting path to search from.

    Returns:
        The project root path, or current directory if not found.
    """
    if start_path is None:
        start_path = Path.cwd()

    start_path = start_path.resolve()
    markers = [
        ".git",
        "pyproject.toml",
        "setup.py",
        "package.json",
        "Cargo.toml",
        "go.mod",
        ".lgrep",
    ]

    current = start_path
    while current != current.parent:
        for marker in markers:
            if (current / marker).exists():
                return current
        current = current.parent

    return start_path
