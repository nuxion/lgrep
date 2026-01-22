"""File reading utilities with encoding detection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import chardet


SUPPORTED_EXTENSIONS = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".go",
    ".rs",
    ".java",
    ".c",
    ".cpp",
    ".h",
    ".hpp",
    ".md",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".sh",
    ".bash",
    ".zsh",
    ".css",
    ".scss",
    ".html",
    ".xml",
    ".sql",
    ".rb",
    ".php",
    ".swift",
    ".kt",
    ".scala",
    ".lua",
    ".r",
    ".R",
    ".vue",
    ".svelte",
}

BINARY_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".bmp",
    ".ico",
    ".svg",
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".zip",
    ".tar",
    ".gz",
    ".rar",
    ".7z",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".bin",
    ".dat",
    ".db",
    ".sqlite",
    ".pyc",
    ".class",
    ".o",
    ".wasm",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".mp3",
    ".mp4",
    ".wav",
    ".avi",
    ".mov",
}


@dataclass
class FileContent:
    """Content of a file with metadata."""

    path: Path
    content: str
    encoding: str
    line_count: int


class FileReader:
    """File reader with encoding detection."""

    def __init__(
        self,
        max_file_size: int = 1024 * 1024,
        supported_extensions: set[str] | None = None,
    ):
        """Initialize the file reader.

        Args:
            max_file_size: Maximum file size to read in bytes.
            supported_extensions: Set of supported file extensions.
        """
        self.max_file_size = max_file_size
        self.supported_extensions = supported_extensions or SUPPORTED_EXTENSIONS

    def is_supported(self, path: Path) -> bool:
        """Check if a file is supported for indexing.

        Args:
            path: Path to the file.

        Returns:
            True if the file is supported.
        """
        if not path.is_file():
            return False

        if path.suffix.lower() in BINARY_EXTENSIONS:
            return False

        if path.suffix.lower() not in self.supported_extensions:
            if not path.suffix:
                return self._is_text_file(path)
            return False

        return True

    def _is_text_file(self, path: Path) -> bool:
        """Check if a file is a text file by reading its content.

        Args:
            path: Path to the file.

        Returns:
            True if the file appears to be text.
        """
        try:
            with open(path, "rb") as f:
                chunk = f.read(1024)
                if b"\x00" in chunk:
                    return False
                return True
        except Exception:
            return False

    def read(self, path: Path) -> FileContent | None:
        """Read a file with encoding detection.

        Args:
            path: Path to the file.

        Returns:
            FileContent object or None if reading fails.
        """
        try:
            if path.stat().st_size > self.max_file_size:
                return None

            with open(path, "rb") as f:
                raw_content = f.read()

            if b"\x00" in raw_content[:1024]:
                return None

            detected = chardet.detect(raw_content)
            encoding = detected.get("encoding") or "utf-8"

            try:
                content = raw_content.decode(encoding)
            except (UnicodeDecodeError, LookupError):
                try:
                    content = raw_content.decode("utf-8", errors="replace")
                    encoding = "utf-8"
                except Exception:
                    return None

            line_count = content.count("\n") + (1 if content and not content.endswith("\n") else 0)

            return FileContent(
                path=path,
                content=content,
                encoding=encoding,
                line_count=line_count,
            )

        except Exception:
            return None

    def read_lines(
        self,
        path: Path,
        start_line: int,
        end_line: int,
    ) -> str | None:
        """Read specific lines from a file.

        Args:
            path: Path to the file.
            start_line: Starting line number (1-indexed).
            end_line: Ending line number (1-indexed, inclusive).

        Returns:
            The requested lines as a string, or None if reading fails.
        """
        file_content = self.read(path)
        if file_content is None:
            return None

        lines = file_content.content.splitlines()
        start_idx = max(0, start_line - 1)
        end_idx = min(len(lines), end_line)

        return "\n".join(lines[start_idx:end_idx])
