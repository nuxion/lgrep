"""CLI entry point for lgrep."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from lgrep import __version__
from lgrep.commands.config_cmd import config_app
from lgrep.commands.index import index_command
from lgrep.commands.repo import repo_app
from lgrep.commands.search import search_command
from lgrep.commands.status import status_command
from lgrep.commands.watch import watch_command


app = typer.Typer(
    name="lgrep",
    help="Local semantic search CLI tool for code and text files.",
    no_args_is_help=True,
    add_completion=False,
)


def version_callback(value: bool) -> None:
    if value:
        typer.echo(f"lgrep version {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        "-v",
        callback=version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """lgrep - Local semantic search for code and text files."""
    pass


@app.command("search", help="Search for semantically similar content (default command)")
def search(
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
    use_global: bool = typer.Option(
        False,
        "--global",
        "-g",
        help="Search the global multi-repository index",
    ),
    repo: Optional[str] = typer.Option(
        None,
        "--repo",
        "-r",
        help="Filter results to a specific repository (name or ID)",
    ),
    agent_files: bool = typer.Option(
        False,
        "--agent-files",
        "-a",
        help="Search only agent files (README.md, AGENTS.md, CLAUDE.md)",
    ),
    json_output: bool = typer.Option(
        False,
        "--json",
        "-j",
        help="Output results as JSON (useful for agents and scripts)",
    ),
) -> None:
    """Search for semantically similar content."""
    search_command(
        query=query,
        path=path,
        limit=limit,
        min_score=min_score,
        file_pattern=file_pattern,
        context=context,
        no_content=no_content,
        files_only=files_only,
        provider=provider,
        model=model,
        use_global=use_global,
        repo=repo,
        agent_files=agent_files,
        json_output=json_output,
    )


@app.command("index")
def index(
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
    index_command(
        path=path,
        provider=provider,
        model=model,
        clear=clear,
        quiet=quiet,
    )


@app.command("watch")
def watch(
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
    watch_command(
        path=path,
        provider=provider,
        model=model,
    )


@app.command("status")
def status(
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
    status_command(path=path)


app.add_typer(config_app, name="config")
app.add_typer(repo_app, name="repo")


if __name__ == "__main__":
    app()
