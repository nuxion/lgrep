"""Search command for lgrep."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import typer

from lgrep.config import Config, get_index_dir
from lgrep.core.searcher import create_searcher
from lgrep.processing.filters import find_project_root
from lgrep.utils.output import console, print_error, print_search_results, print_warning


def search_command(
    query: str = typer.Argument(
        ...,
        help="Search query",
    ),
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
    limit: Optional[int] = typer.Option(
        None,
        "--limit",
        "-n",
        help="Maximum number of results",
    ),
    min_score: Optional[float] = typer.Option(
        None,
        "--min-score",
        "-s",
        help="Minimum similarity score (0-1)",
    ),
    file_pattern: Optional[str] = typer.Option(
        None,
        "--file",
        "-f",
        help="Filter results by file path pattern",
    ),
    context: int = typer.Option(
        0,
        "--context",
        "-C",
        help="Number of context lines before/after",
    ),
    no_content: bool = typer.Option(
        False,
        "--no-content",
        help="Only show file paths, not content",
    ),
    files_only: bool = typer.Option(
        False,
        "--files",
        "-l",
        help="List matching files only",
    ),
    provider: Optional[str] = typer.Option(
        None,
        "--provider",
        help="Embedding provider (local, openai)",
    ),
    model: Optional[str] = typer.Option(
        None,
        "--model",
        help="Embedding model name",
    ),
) -> None:
    """Search for semantically similar content."""
    project_path = path or find_project_root()

    index_dir = get_index_dir(project_path)
    if not index_dir.exists():
        print_error(f"No index found at {index_dir}")
        print_warning("Run 'lgrep index' first to create an index.")
        raise typer.Exit(1)

    try:
        config = Config.load()
        searcher = create_searcher(
            project_path=project_path,
            config=config,
            provider=provider,
            model=model,
        )

        if searcher.vector_store.count() == 0:
            print_error("Index is empty.")
            print_warning("Run 'lgrep index' to populate the index.")
            raise typer.Exit(1)

        start_time = time.time()

        if files_only:
            files = searcher.search_files(
                query=query,
                limit=limit,
                min_score=min_score,
            )
            duration_ms = (time.time() - start_time) * 1000

            if not files:
                console.print(f"\n[yellow]No files found for:[/yellow] {query}")
            else:
                console.print()
                for file_path, score in files:
                    score_percent = score * 100
                    console.print(f"[cyan]{file_path}[/cyan] [dim]({score_percent:.1f}%)[/dim]")
                console.print()

            console.print(f"[dim]Found {len(files)} files in {duration_ms:.0f}ms[/dim]\n")

        else:
            hits = searcher.search(
                query=query,
                limit=limit,
                min_score=min_score,
                file_pattern=file_pattern,
                context_lines=context,
            )
            duration_ms = (time.time() - start_time) * 1000

            print_search_results(
                hits=hits,
                query=query,
                duration_ms=duration_ms,
                show_content=not no_content,
            )

    except Exception as e:
        print_error(str(e))
        raise typer.Exit(1)
