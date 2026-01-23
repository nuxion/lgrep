"""Search command for lgrep."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

import typer

from lgrep.config import Config, get_index_dir
from lgrep.core.searcher import SearchHit, create_global_searcher, create_searcher
from lgrep.processing.filters import find_project_root
from lgrep.utils.output import console, print_error, print_search_results, print_warning


def hits_to_json(hits: list[SearchHit], query: str, duration_ms: float) -> str:
    """Convert search hits to JSON string."""
    results = []
    for hit in hits:
        result = {
            "file_path": hit.file_path,
            "start_line": hit.start_line,
            "end_line": hit.end_line,
            "score": round(hit.score, 4),
            "content": hit.content,
        }
        if hit.context_before:
            result["context_before"] = hit.context_before
        if hit.context_after:
            result["context_after"] = hit.context_after
        if hit.repo_id:
            result["repo_id"] = hit.repo_id
            result["repo_name"] = hit.repo_name
            result["repo_url"] = hit.repo_url
        if hit.is_agent_file:
            result["is_agent_file"] = True
        results.append(result)

    return json.dumps({
        "query": query,
        "duration_ms": round(duration_ms, 2),
        "count": len(results),
        "results": results,
    }, indent=2)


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
    # Determine if we should use global search
    use_global_search = use_global or repo is not None or agent_files

    if use_global_search:
        # Use global multi-repo index
        from lgrep.repo.registry import GLOBAL_INDEX_DIR, RepoRegistry

        if not GLOBAL_INDEX_DIR.exists():
            if json_output:
                print(json.dumps({"error": "No global index found"}))
            else:
                print_error("No global index found.")
                print_warning("Run 'lgrep repo add <url_or_path>' to add repositories.")
            raise typer.Exit(1)

        # Resolve repo name to repo_id if provided
        repo_id = None
        if repo:
            registry = RepoRegistry()
            repo_obj = registry.get(repo)
            if not repo_obj:
                if json_output:
                    print(json.dumps({"error": f"Repository not found: {repo}"}))
                else:
                    print_error(f"Repository not found: {repo}")
                raise typer.Exit(1)
            repo_id = repo_obj.id

        try:
            config = Config.load()
            searcher = create_global_searcher(
                config=config,
                provider=provider,
                model=model,
            )

            if searcher.vector_store.count() == 0:
                if json_output:
                    print(json.dumps({"error": "Global index is empty"}))
                else:
                    print_error("Global index is empty.")
                    print_warning("Run 'lgrep repo add <url_or_path>' to add repositories.")
                raise typer.Exit(1)

            start_time = time.time()

            hits = searcher.search(
                query=query,
                limit=limit,
                min_score=min_score,
                file_pattern=file_pattern,
                context_lines=context,
                repo_id=repo_id,
                agent_files_only=agent_files,
            )
            duration_ms = (time.time() - start_time) * 1000

            if json_output:
                print(hits_to_json(hits, query, duration_ms))
            else:
                print_search_results(
                    hits=hits,
                    query=query,
                    duration_ms=duration_ms,
                    show_content=not no_content,
                    show_repo=True,
                )

        except Exception as e:
            if json_output:
                print(json.dumps({"error": str(e)}))
            else:
                print_error(str(e))
            raise typer.Exit(1)

    else:
        # Use local project index (original behavior)
        project_path = path or find_project_root()

        index_dir = get_index_dir(project_path)
        if not index_dir.exists():
            if json_output:
                print(json.dumps({"error": f"No index found at {index_dir}"}))
            else:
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
                if json_output:
                    print(json.dumps({"error": "Index is empty"}))
                else:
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

                if json_output:
                    print(json.dumps({
                        "query": query,
                        "duration_ms": round(duration_ms, 2),
                        "count": len(files),
                        "files": [{"path": f, "score": round(s, 4)} for f, s in files],
                    }, indent=2))
                else:
                    if not files:
                        console.print(f"\n[yellow]No files found for:[/yellow] {query}")
                    else:
                        console.print()
                        for file_path, score in files:
                            score_percent = score * 100
                            console.print(
                                f"[cyan]{file_path}[/cyan] [dim]({score_percent:.1f}%)[/dim]"
                            )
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

                if json_output:
                    print(hits_to_json(hits, query, duration_ms))
                else:
                    print_search_results(
                        hits=hits,
                        query=query,
                        duration_ms=duration_ms,
                        show_content=not no_content,
                    )

        except Exception as e:
            if json_output:
                print(json.dumps({"error": str(e)}))
            else:
                print_error(str(e))
            raise typer.Exit(1)
