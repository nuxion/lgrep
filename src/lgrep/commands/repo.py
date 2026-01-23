"""Repository management CLI commands."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from lgrep.repo import RepoManager, RepoRegistry

console = Console()
repo_app = typer.Typer(name="repo", help="Manage repositories for global search.")


def _progress_callback(message: str) -> None:
    """Print progress messages."""
    console.print(f"[dim]{message}[/dim]")


@repo_app.command("add")
def add(
    target: str = typer.Argument(
        ...,
        help="GitHub URL (https://github.com/owner/repo) or local path",
    ),
    url: Optional[str] = typer.Option(
        None,
        "--url",
        "-u",
        help="GitHub URL to associate with a local folder",
    ),
    branch: str = typer.Option(
        "main",
        "--branch",
        "-b",
        help="Git branch to clone (for GitHub repos)",
    ),
    name: Optional[str] = typer.Option(
        None,
        "--name",
        "-n",
        help="Custom name for the repository",
    ),
) -> None:
    """Add a repository (GitHub URL or local path) for global search."""
    manager = RepoManager(progress_callback=_progress_callback)

    try:
        # Detect if target is a GitHub URL or local path
        if target.startswith("https://github.com/") or target.startswith("git@github.com:"):
            repo = manager.add_github_repo(url=target, branch=branch)
        else:
            # Local path
            local_path = Path(target).expanduser().resolve()
            repo = manager.add_local_repo(path=local_path, github_url=url, name=name)

        console.print(f"\n[green]Successfully added repository:[/green] {repo.name}")
        console.print(f"  ID: {repo.id}")
        console.print(f"  Source: {repo.source}")
        if repo.github_url:
            console.print(f"  URL: {repo.github_url}")
        console.print(f"  Path: {repo.local_path}")
        if repo.agent_files:
            console.print(f"  Agent files: {', '.join(repo.agent_files)}")

    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)
    except RuntimeError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@repo_app.command("list")
def list_repos() -> None:
    """List all registered repositories."""
    registry = RepoRegistry()
    repos = registry.list_all()

    if not repos:
        console.print("[dim]No repositories registered yet.[/dim]")
        console.print("\nUse [bold]lgrep repo add[/bold] to add a repository.")
        return

    table = Table(title="Registered Repositories")
    table.add_column("Name", style="cyan")
    table.add_column("ID", style="dim")
    table.add_column("Source", style="green")
    table.add_column("URL/Path")
    table.add_column("Agent Files", style="yellow")

    manager = RepoManager(registry=registry)

    for repo in repos:
        stats = manager.get_repo_stats(repo)
        agent_files_str = str(len(repo.agent_files)) if repo.agent_files else "-"

        # Show URL for github repos, path for local
        location = repo.github_url if repo.github_url else repo.local_path

        table.add_row(
            repo.name,
            repo.id,
            repo.source,
            location,
            agent_files_str,
        )

    console.print(table)


@repo_app.command("remove")
def remove(
    name: str = typer.Argument(
        ...,
        help="Repository name or ID to remove",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Skip confirmation prompt",
    ),
) -> None:
    """Remove a repository from the registry and index."""
    registry = RepoRegistry()
    repo = registry.get(name)

    if not repo:
        console.print(f"[red]Error:[/red] Repository not found: {name}")
        raise typer.Exit(1)

    if not force:
        confirm = typer.confirm(
            f"Remove repository '{repo.name}' from the index? "
            f"{'(This will also delete cloned files)' if repo.source == 'github' else ''}"
        )
        if not confirm:
            console.print("[dim]Cancelled.[/dim]")
            return

    manager = RepoManager(registry=registry, progress_callback=_progress_callback)
    if manager.remove_repo(name):
        console.print(f"[green]Removed repository:[/green] {repo.name}")
    else:
        console.print(f"[red]Failed to remove repository:[/red] {name}")
        raise typer.Exit(1)


@repo_app.command("sync")
def sync(
    name: Optional[str] = typer.Argument(
        None,
        help="Repository name or ID to sync (syncs all if not specified)",
    ),
) -> None:
    """Sync and re-index repositories (git pull for remote repos)."""
    registry = RepoRegistry()
    manager = RepoManager(registry=registry, progress_callback=_progress_callback)

    if name:
        repo = registry.get(name)
        if not repo:
            console.print(f"[red]Error:[/red] Repository not found: {name}")
            raise typer.Exit(1)

        console.print(f"\n[bold]Syncing {repo.name}...[/bold]")
        if manager.sync_repo(name):
            console.print(f"[green]Successfully synced:[/green] {repo.name}")
        else:
            console.print(f"[red]Failed to sync:[/red] {name}")
            raise typer.Exit(1)
    else:
        # Sync all repos
        repos = registry.list_all()
        if not repos:
            console.print("[dim]No repositories registered.[/dim]")
            return

        for repo in repos:
            console.print(f"\n[bold]Syncing {repo.name}...[/bold]")
            try:
                manager.sync_repo(repo.id)
                console.print(f"[green]Successfully synced:[/green] {repo.name}")
            except Exception as e:
                console.print(f"[red]Failed to sync {repo.name}:[/red] {e}")


@repo_app.command("info")
def info(
    name: str = typer.Argument(
        ...,
        help="Repository name or ID",
    ),
) -> None:
    """Show detailed information about a repository."""
    registry = RepoRegistry()
    repo = registry.get(name)

    if not repo:
        console.print(f"[red]Error:[/red] Repository not found: {name}")
        raise typer.Exit(1)

    manager = RepoManager(registry=registry)
    stats = manager.get_repo_stats(repo)

    console.print(f"\n[bold cyan]{repo.name}[/bold cyan]")
    console.print(f"  ID: {repo.id}")
    console.print(f"  Source: {repo.source}")
    if repo.github_url:
        console.print(f"  GitHub URL: {repo.github_url}")
    console.print(f"  Local path: {repo.local_path}")
    console.print(f"  Branch: {repo.branch}")
    console.print(f"  Last indexed: {repo.last_indexed or 'Never'}")
    console.print(f"  Chunks in index: {stats['chunk_count']}")

    if repo.agent_files:
        console.print("\n[bold yellow]Agent Files:[/bold yellow]")
        for agent_file in repo.agent_files:
            console.print(f"    {agent_file}")
    else:
        console.print("\n[dim]No agent files found (README.md, AGENTS.md, CLAUDE.md)[/dim]")
