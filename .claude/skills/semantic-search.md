# Semantic Code Search Skill

Use `lgrep` to perform semantic search across the codebase. This finds code by meaning, not just literal text matching.

## Usage

When you need to find code related to a concept, use the Bash tool to run lgrep:

```bash
lgrep search "<your query>" --json
```

## Examples

### Find authentication logic
```bash
lgrep search "user authentication and login handling" --json
```

### Find error handling patterns
```bash
lgrep search "how errors are caught and handled" --json
```

### Find database operations
```bash
lgrep search "database queries and transactions" --json
```

### Search only in specific file types
```bash
lgrep search "API endpoint definitions" --file "*.py" --json
```

### Search across all indexed repositories
```bash
lgrep search "rate limiting implementation" --global --json
```

### Search only agent instruction files
```bash
lgrep search "coding conventions" --agent-files --json
```

## Output Format

The `--json` flag returns structured results:

```json
{
  "query": "authentication",
  "duration_ms": 45.23,
  "count": 3,
  "results": [
    {
      "file_path": "src/auth/login.py",
      "start_line": 15,
      "end_line": 28,
      "score": 0.8721,
      "content": "def authenticate_user(username, password):\n    ...",
      "repo_name": "my-project"
    }
  ]
}
```

## When to Use

- **Finding implementations**: "where is the payment processing logic"
- **Understanding patterns**: "how are API responses formatted"
- **Locating tests**: "tests for user registration"
- **Finding configurations**: "environment variable handling"
- **Cross-repo search**: Use `--global` to search all indexed repositories

## Tips

1. Use natural language queries - lgrep uses semantic embeddings
2. Add `--limit 5` to reduce results if too many matches
3. Add `--min-score 0.7` to only get high-confidence matches
4. Use `--context 3` to include surrounding lines
5. Always use `--json` for programmatic parsing
