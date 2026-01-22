"""Config command for lgrep."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from lgrep.config import Config, LOCAL_CONFIG_DIR, DEFAULT_CONFIG_FILENAME
from lgrep.processing.filters import find_project_root
from lgrep.utils.output import console, print_error, print_success


config_app = typer.Typer(help="Configuration management")


@config_app.command("init")
def config_init(
    path: Optional[Path] = typer.Option(
        None,
        "--path",
        "-p",
        help="Project path (default: current directory)",
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Overwrite existing config",
    ),
) -> None:
    """Initialize a new configuration file."""
    project_path = path or find_project_root()
    config_path = project_path / LOCAL_CONFIG_DIR / DEFAULT_CONFIG_FILENAME

    if config_path.exists() and not force:
        print_error(f"Config already exists at {config_path}")
        console.print("[dim]Use --force to overwrite[/dim]")
        raise typer.Exit(1)

    try:
        config = Config()
        config.save(config_path)
        print_success(f"Created config at {config_path}")

    except Exception as e:
        print_error(str(e))
        raise typer.Exit(1)


@config_app.command("show")
def config_show(
    path: Optional[Path] = typer.Option(
        None,
        "--path",
        "-p",
        help="Project path (default: current directory)",
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
) -> None:
    """Show current configuration."""
    try:
        config = Config.load()

        console.print("\n[bold]Current Configuration[/bold]\n")
        console.print("[cyan]Embedding:[/cyan]")
        console.print(f"  provider: {config.embedding.provider}")
        console.print(f"  model: {config.embedding.model}")

        console.print("\n[cyan]Index:[/cyan]")
        console.print(f"  chunk_size: {config.index.chunk_size}")
        console.print(f"  chunk_overlap: {config.index.chunk_overlap}")
        console.print(f"  include: {config.index.include}")
        console.print(f"  exclude: {config.index.exclude}")

        console.print("\n[cyan]Search:[/cyan]")
        console.print(f"  default_limit: {config.search.default_limit}")
        console.print(f"  min_score: {config.search.min_score}")
        console.print()

    except Exception as e:
        print_error(str(e))
        raise typer.Exit(1)


@config_app.command("path")
def config_path() -> None:
    """Show config file path."""
    config = Config.load()
    if config.index_path:
        console.print(str(config.index_path / DEFAULT_CONFIG_FILENAME))
    else:
        console.print("[dim]No config file found (using defaults)[/dim]")
