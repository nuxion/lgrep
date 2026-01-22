"""Index command for lgrep."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from lgrep.config import Config
from lgrep.core.indexer import create_indexer
from lgrep.processing.filters import find_project_root
from lgrep.utils.output import (
    console,
    print_error,
    print_index_progress,
    print_index_stats,
    print_success,
)


def index_command(
    path: Optional[Path] = typer.Argument(
        None,
        help="Directory to index (default: current directory)",
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
    provider: Optional[str] = typer.Option(
        None,
        "--provider",
        "-p",
        help="Embedding provider (local, openai)",
    ),
    model: Optional[str] = typer.Option(
        None,
        "--model",
        "-m",
        help="Embedding model name",
    ),
    clear: bool = typer.Option(
        False,
        "--clear",
        "-c",
        help="Clear existing index before indexing",
    ),
    quiet: bool = typer.Option(
        False,
        "--quiet",
        "-q",
        help="Suppress progress output",
    ),
) -> None:
    """Index a directory for semantic search."""
    project_path = path or find_project_root()

    console.print(f"[cyan]Indexing:[/cyan] {project_path}")

    try:
        config = Config.load()
        indexer = create_indexer(
            project_path=project_path,
            config=config,
            provider=provider,
            model=model,
        )

        if clear:
            console.print("[yellow]Clearing existing index...[/yellow]")
            indexer.vector_store.clear()

        progress_callback = None if quiet else print_index_progress

        stats = indexer.index_directory(
            directory=project_path,
            progress_callback=progress_callback,
        )

        if not quiet:
            console.print()

        print_index_stats(
            files_indexed=stats.files_indexed,
            chunks_created=stats.chunks_created,
            files_skipped=stats.files_skipped,
            files_failed=stats.files_failed,
            duration_seconds=stats.duration_seconds,
        )

        print_success("Index created successfully!")

    except Exception as e:
        print_error(str(e))
        raise typer.Exit(1)
