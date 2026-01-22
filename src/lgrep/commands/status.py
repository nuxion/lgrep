"""Status command for lgrep."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from lgrep.config import Config, get_index_dir
from lgrep.processing.filters import find_project_root
from lgrep.storage.chroma_store import ChromaStore
from lgrep.utils.output import print_error, print_status, print_warning


def status_command(
    path: Optional[Path] = typer.Option(
        None,
        "--path",
        "-p",
        help="Project path (default: auto-detect)",
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
) -> None:
    """Show index status and statistics."""
    project_path = path or find_project_root()

    index_dir = get_index_dir(project_path)
    if not index_dir.exists():
        print_error(f"No index found at {index_dir}")
        print_warning("Run 'lgrep index' first to create an index.")
        raise typer.Exit(1)

    try:
        config = Config.load()

        store = ChromaStore(persist_directory=index_dir)
        total_chunks = store.count()
        indexed_files = store.get_files()

        print_status(
            total_chunks=total_chunks,
            total_files=len(indexed_files),
            index_path=str(index_dir),
            embedding_provider=config.embedding.provider,
            embedding_model=config.embedding.model,
        )

    except Exception as e:
        print_error(str(e))
        raise typer.Exit(1)
