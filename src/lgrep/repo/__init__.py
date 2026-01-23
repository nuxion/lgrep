"""Multi-repository support module."""

from lgrep.repo.manager import RepoManager
from lgrep.repo.registry import (
    AGENT_FILES,
    GLOBAL_INDEX_DIR,
    GLOBAL_LGREP_DIR,
    REPOS_DIR,
    REPOS_FILE,
    Repository,
    RepoRegistry,
    generate_repo_id,
    normalize_github_url,
    parse_github_url,
)

__all__ = [
    "AGENT_FILES",
    "GLOBAL_INDEX_DIR",
    "GLOBAL_LGREP_DIR",
    "REPOS_DIR",
    "REPOS_FILE",
    "RepoManager",
    "RepoRegistry",
    "Repository",
    "generate_repo_id",
    "normalize_github_url",
    "parse_github_url",
]
