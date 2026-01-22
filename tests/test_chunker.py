"""Tests for the text chunker."""

import pytest

from lgrep.processing.chunker import TextChunker, Chunk


class TestTextChunker:
    """Tests for TextChunker class."""

    def test_empty_text(self):
        """Test chunking empty text."""
        chunker = TextChunker(chunk_size=100, chunk_overlap=10)
        chunks = chunker.chunk("")
        assert chunks == []

    def test_whitespace_only(self):
        """Test chunking whitespace-only text."""
        chunker = TextChunker(chunk_size=100, chunk_overlap=10)
        chunks = chunker.chunk("   \n\n   ")
        assert chunks == []

    def test_single_chunk(self):
        """Test text that fits in a single chunk."""
        chunker = TextChunker(chunk_size=100, chunk_overlap=10)
        text = "Hello, world!\nThis is a test."
        chunks = chunker.chunk(text)

        assert len(chunks) == 1
        assert chunks[0].content == text
        assert chunks[0].start_line == 1
        assert chunks[0].end_line == 2
        assert chunks[0].chunk_index == 0

    def test_multiple_chunks(self):
        """Test text that spans multiple chunks."""
        chunker = TextChunker(chunk_size=50, chunk_overlap=10)
        text = "Line 1\nLine 2\nLine 3\nLine 4\nLine 5\nLine 6\nLine 7\nLine 8"
        chunks = chunker.chunk(text)

        assert len(chunks) > 1
        assert chunks[0].chunk_index == 0
        assert chunks[0].start_line == 1

        for i, chunk in enumerate(chunks):
            assert chunk.chunk_index == i
            assert chunk.content.strip() != ""

    def test_line_tracking(self):
        """Test that line numbers are tracked correctly."""
        chunker = TextChunker(chunk_size=20, chunk_overlap=5)
        text = "Line 1\nLine 2\nLine 3"
        chunks = chunker.chunk(text)

        assert chunks[0].start_line == 1

    def test_chunk_by_lines(self):
        """Test chunking by line count."""
        chunker = TextChunker()
        text = "\n".join([f"Line {i}" for i in range(1, 51)])
        chunks = chunker.chunk_by_lines(text, lines_per_chunk=10, overlap_lines=2)

        assert len(chunks) > 0
        for chunk in chunks:
            assert chunk.content.strip() != ""


class TestChunk:
    """Tests for Chunk dataclass."""

    def test_chunk_creation(self):
        """Test creating a Chunk."""
        chunk = Chunk(
            content="test content",
            start_line=1,
            end_line=5,
            chunk_index=0,
        )

        assert chunk.content == "test content"
        assert chunk.start_line == 1
        assert chunk.end_line == 5
        assert chunk.chunk_index == 0
