# Claude Instructions for lgrep

This project is `lgrep-cli`, a semantic search CLI tool for code.

## Using lgrep in This Project

Before searching, ensure the project is indexed:

```bash
lgrep index .
```

Then search semantically:

```bash
# Human-readable output
lgrep search "your query"

# JSON output for programmatic use
lgrep search "your query" --json
```

## Available Skills

### /semantic-search
Perform semantic code search. See `.claude/skills/semantic-search.md` for details.

## Project Structure

- `src/lgrep/` - Main package
  - `cli.py` - CLI entry point (Typer)
  - `core/` - Indexer and Searcher logic
  - `repo/` - Multi-repository management
  - `storage/` - ChromaDB vector store
  - `embeddings/` - Embedding providers (FastEmbed, OpenAI)
  - `processing/` - File reading, chunking, filtering
  - `commands/` - CLI command implementations

## Key Commands

```bash
# Index current project
lgrep index .

# Search locally
lgrep search "query" --json

# Multi-repo: add repository
lgrep repo add https://github.com/owner/repo
lgrep repo add /local/path

# Multi-repo: search globally
lgrep search "query" --global --json

# Search only agent files (README.md, AGENTS.md, CLAUDE.md)
lgrep search "instructions" --agent-files --json
```

## Development

```bash
# Install in dev mode
pip install -e ".[dev]"

# Run tests
pytest tests/

# Build binary locally
./scripts/build-binary.sh
```
