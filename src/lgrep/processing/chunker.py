"""Text chunking strategies for indexing."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Chunk:
    """A chunk of text with metadata."""

    content: str
    start_line: int
    end_line: int
    chunk_index: int


class TextChunker:
    """Sliding window text chunker with line tracking."""

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ):
        """Initialize the chunker.

        Args:
            chunk_size: Target chunk size in characters.
            chunk_overlap: Overlap between chunks in characters.
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk(self, text: str) -> list[Chunk]:
        """Split text into chunks with line tracking.

        Args:
            text: Text to chunk.

        Returns:
            List of Chunk objects.
        """
        if not text.strip():
            return []

        lines = text.splitlines(keepends=True)
        chunks = []
        current_chunk_lines: list[str] = []
        current_chunk_start = 1
        current_char_count = 0
        chunk_index = 0

        line_num = 1
        for line in lines:
            line_len = len(line)

            if current_char_count + line_len > self.chunk_size and current_chunk_lines:
                chunk_content = "".join(current_chunk_lines).rstrip()
                if chunk_content:
                    chunks.append(
                        Chunk(
                            content=chunk_content,
                            start_line=current_chunk_start,
                            end_line=line_num - 1,
                            chunk_index=chunk_index,
                        )
                    )
                    chunk_index += 1

                overlap_chars = 0
                overlap_lines: list[str] = []
                for prev_line in reversed(current_chunk_lines):
                    overlap_chars += len(prev_line)
                    if overlap_chars <= self.chunk_overlap:
                        overlap_lines.insert(0, prev_line)
                    else:
                        break

                current_chunk_lines = overlap_lines
                current_chunk_start = line_num - len(overlap_lines)
                current_char_count = sum(len(l) for l in current_chunk_lines)

            current_chunk_lines.append(line)
            current_char_count += line_len
            line_num += 1

        if current_chunk_lines:
            chunk_content = "".join(current_chunk_lines).rstrip()
            if chunk_content:
                chunks.append(
                    Chunk(
                        content=chunk_content,
                        start_line=current_chunk_start,
                        end_line=line_num - 1,
                        chunk_index=chunk_index,
                    )
                )

        return chunks

    def chunk_by_lines(
        self,
        text: str,
        lines_per_chunk: int = 20,
        overlap_lines: int = 3,
    ) -> list[Chunk]:
        """Split text into chunks by line count.

        Args:
            text: Text to chunk.
            lines_per_chunk: Number of lines per chunk.
            overlap_lines: Number of overlapping lines.

        Returns:
            List of Chunk objects.
        """
        if not text.strip():
            return []

        lines = text.splitlines()
        chunks = []
        chunk_index = 0

        i = 0
        while i < len(lines):
            end_idx = min(i + lines_per_chunk, len(lines))
            chunk_lines = lines[i:end_idx]
            chunk_content = "\n".join(chunk_lines)

            if chunk_content.strip():
                chunks.append(
                    Chunk(
                        content=chunk_content,
                        start_line=i + 1,
                        end_line=end_idx,
                        chunk_index=chunk_index,
                    )
                )
                chunk_index += 1

            i = end_idx - overlap_lines
            if i <= 0 or end_idx >= len(lines):
                break
            i = max(i, 1)

        return chunks
