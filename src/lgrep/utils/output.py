"""Rich console output utilities."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from lgrep.core.searcher import SearchHit


console = Console()


def print_search_results(
    hits: list[SearchHit],
    query: str,
    duration_ms: float,
    show_content: bool = True,
    show_repo: bool = False,
) -> None:
    """Print search results in a formatted way.

    Args:
        hits: List of search hits.
        query: Original search query.
        duration_ms: Search duration in milliseconds.
        show_content: Whether to show content snippets.
        show_repo: Whether to show repository information (for multi-repo search).
    """
    if not hits:
        console.print(f"\n[yellow]No results found for:[/yellow] {query}")
        console.print(f"[dim]Search completed in {duration_ms:.0f}ms[/dim]\n")
        return

    console.print()

    for hit in hits:
        score_color = "green" if hit.score >= 0.8 else "yellow" if hit.score >= 0.6 else "red"
        header = Text()

        # Show repo name if in multi-repo mode
        if show_repo and hit.repo_name:
            header.append(f"[{hit.repo_name}] ", style="bold magenta")

        header.append(f"./{hit.file_path}", style="bold cyan")
        header.append(f":{hit.start_line}-{hit.end_line}", style="dim")
        header.append("         ", style="")
        header.append(f"({hit.score_percent:.1f}% match)", style=f"bold {score_color}")

        # Add agent file indicator
        if hit.is_agent_file:
            header.append(" ", style="")
            header.append("[AGENT]", style="bold yellow")

        console.print(header)

        if show_content and hit.content:
            lexer = _get_lexer_for_file(hit.file_path)
            syntax = Syntax(
                hit.content.strip(),
                lexer,
                theme="monokai",
                line_numbers=True,
                start_line=hit.start_line,
                word_wrap=True,
            )
            console.print(Panel(syntax, border_style="dim", padding=(0, 1)))

        console.print()

    console.print(f"[dim]Found {len(hits)} results in {duration_ms:.0f}ms[/dim]\n")


def print_index_progress(
    file_path: str,
    current: int,
    total: int,
) -> None:
    """Print indexing progress.

    Args:
        file_path: Current file being indexed.
        current: Current file number.
        total: Total number of files.
    """
    progress = current / total * 100 if total > 0 else 0
    console.print(
        f"[dim][{current}/{total}][/dim] "
        f"[cyan]{file_path}[/cyan] "
        f"[dim]({progress:.1f}%)[/dim]",
        end="\r",
    )


def print_index_stats(
    files_indexed: int,
    chunks_created: int,
    files_skipped: int,
    files_failed: int,
    duration_seconds: float,
) -> None:
    """Print indexing statistics.

    Args:
        files_indexed: Number of files indexed.
        chunks_created: Number of chunks created.
        files_skipped: Number of files skipped.
        files_failed: Number of files that failed.
        duration_seconds: Duration in seconds.
    """
    console.print()
    table = Table(title="Indexing Complete", show_header=False, border_style="dim")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Files indexed", str(files_indexed))
    table.add_row("Chunks created", str(chunks_created))
    if files_skipped > 0:
        table.add_row("Files skipped", str(files_skipped))
    if files_failed > 0:
        table.add_row("Files failed", str(files_failed))
    table.add_row("Duration", f"{duration_seconds:.2f}s")

    console.print(table)
    console.print()


def print_status(
    total_chunks: int,
    total_files: int,
    index_path: str,
    embedding_provider: str,
    embedding_model: str,
) -> None:
    """Print index status information.

    Args:
        total_chunks: Total number of indexed chunks.
        total_files: Total number of indexed files.
        index_path: Path to the index.
        embedding_provider: Embedding provider name.
        embedding_model: Embedding model name.
    """
    table = Table(title="Index Status", show_header=False, border_style="dim")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Total files", str(total_files))
    table.add_row("Total chunks", str(total_chunks))
    table.add_row("Index path", index_path)
    table.add_row("Embedding provider", embedding_provider)
    table.add_row("Embedding model", embedding_model)

    console.print()
    console.print(table)
    console.print()


def print_watch_event(file_path: str, action: str) -> None:
    """Print a watch mode event.

    Args:
        file_path: Path to the file.
        action: Action that occurred (created, modified, deleted).
    """
    action_colors = {
        "created": "green",
        "modified": "yellow",
        "deleted": "red",
    }
    color = action_colors.get(action, "white")
    console.print(f"[{color}][{action}][/{color}] {file_path}")


def print_error(message: str) -> None:
    """Print an error message.

    Args:
        message: Error message to print.
    """
    console.print(f"[red]Error:[/red] {message}")


def print_warning(message: str) -> None:
    """Print a warning message.

    Args:
        message: Warning message to print.
    """
    console.print(f"[yellow]Warning:[/yellow] {message}")


def print_success(message: str) -> None:
    """Print a success message.

    Args:
        message: Success message to print.
    """
    console.print(f"[green]{message}[/green]")


def _get_lexer_for_file(file_path: str) -> str:
    """Get the Pygments lexer name for a file.

    Args:
        file_path: Path to the file.

    Returns:
        Lexer name string.
    """
    extension_map = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".tsx": "tsx",
        ".jsx": "jsx",
        ".go": "go",
        ".rs": "rust",
        ".java": "java",
        ".c": "c",
        ".cpp": "cpp",
        ".h": "c",
        ".hpp": "cpp",
        ".md": "markdown",
        ".json": "json",
        ".yaml": "yaml",
        ".yml": "yaml",
        ".toml": "toml",
        ".sh": "bash",
        ".bash": "bash",
        ".zsh": "zsh",
        ".css": "css",
        ".scss": "scss",
        ".html": "html",
        ".xml": "xml",
        ".sql": "sql",
        ".rb": "ruby",
        ".php": "php",
        ".swift": "swift",
        ".kt": "kotlin",
        ".scala": "scala",
        ".lua": "lua",
        ".r": "r",
        ".R": "r",
        ".vue": "vue",
        ".svelte": "svelte",
    }

    for ext, lexer in extension_map.items():
        if file_path.endswith(ext):
            return lexer

    return "text"
