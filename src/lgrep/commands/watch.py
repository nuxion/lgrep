"""Watch command for lgrep."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from lgrep.config import Config
from lgrep.core.watcher import create_watcher
from lgrep.processing.filters import find_project_root
from lgrep.utils.output import console, print_error, print_watch_event


def watch_command(
    path: Optional[Path] = typer.Argument(
        None,
        help="Directory to watch (default: current directory)",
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
) -> None:
    """Watch a directory and automatically reindex on changes."""
    project_path = path or find_project_root()

    console.print(f"[cyan]Watching:[/cyan] {project_path}")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")

    try:
        config = Config.load()

        def on_index(file_path: str, action: str) -> None:
            print_watch_event(file_path, action)

        watcher = create_watcher(
            project_path=project_path,
            config=config,
            provider=provider,
            model=model,
            on_index=on_index,
        )

        watcher.run_forever()

    except KeyboardInterrupt:
        console.print("\n[yellow]Watch mode stopped[/yellow]")

    except Exception as e:
        print_error(str(e))
        raise typer.Exit(1)
