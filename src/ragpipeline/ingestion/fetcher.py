import logging
from pathlib import Path

from git import GitCommandError, InvalidGitRepositoryError, Repo

logger = logging.getLogger(__name__)


def clone_or_pull(repo_url: str, local_path: Path) -> str:
    """Clone repo_url into local_path if absent, otherwise pull. Returns HEAD SHA."""
    try:
        if local_path.exists() and (local_path / ".git").exists():
            logger.info("Pulling existing repo at %s", local_path)
            repo = Repo(local_path)
            repo.remotes.origin.pull()
        else:
            logger.info("Cloning %s into %s", repo_url, local_path)
            repo = Repo.clone_from(repo_url, local_path)
    except InvalidGitRepositoryError as exc:
        logger.error("Path exists but is not a valid git repo: %s", local_path)
        raise InvalidGitRepositoryError(f"Not a valid git repository: {local_path}") from exc
    except GitCommandError as exc:
        logger.error("Git operation failed for %s: %s", repo_url, exc)
        raise GitCommandError(exc.command, exc.status, exc.stderr) from exc

    sha = str(repo.head.commit.hexsha)
    logger.debug("HEAD SHA: %s", sha)
    return sha


def get_changed_files(
    repo_path: Path,
    since_sha: str | None,
    docs_path: str,
    file_globs: list[str],
) -> list[Path]:
    """Return files under docs_path matching file_globs that changed since since_sha.

    If since_sha is None, returns all matching files (full ingest).
    """
    docs_root = repo_path / docs_path

    if since_sha is None:
        logger.debug("No since_sha — returning all matching files under %s", docs_root)
        return _glob_all(docs_root, file_globs)

    try:
        repo = Repo(repo_path)
        base_commit = repo.commit(since_sha)
    except InvalidGitRepositoryError as exc:
        logger.error("Not a valid git repository: %s", repo_path)
        raise InvalidGitRepositoryError(f"Not a valid git repository: {repo_path}") from exc
    except (ValueError, GitCommandError) as exc:
        logger.error("SHA '%s' not found in repo %s: %s", since_sha, repo_path, exc)
        raise ValueError(f"Could not resolve SHA '{since_sha}' in {repo_path}") from exc

    head_commit = repo.head.commit
    diff = base_commit.diff(head_commit)
    changed_paths = {item.b_path or item.a_path for item in diff}
    logger.debug("Changed paths since %s: %d files", since_sha, len(changed_paths))

    docs_root_resolved = docs_root.resolve()
    matched: list[Path] = []
    for rel_str in changed_paths:
        abs_path = (repo_path / rel_str).resolve()
        if not abs_path.exists():
            continue
        if not abs_path.is_relative_to(docs_root_resolved):
            continue
        rel_to_docs = abs_path.relative_to(docs_root_resolved)
        if _matches_any_glob(rel_to_docs, file_globs):
            matched.append(abs_path)

    logger.info("Found %d changed files matching globs", len(matched))
    return matched


def _matches_any_glob(rel_path: Path, file_globs: list[str]) -> bool:
    # Prepend a dummy root so Path.match has a parent segment to anchor ** against.
    anchored = Path("x") / rel_path
    return any(anchored.match(glob) for glob in file_globs)


def _glob_all(docs_root: Path, file_globs: list[str]) -> list[Path]:
    results: list[Path] = []
    for glob in file_globs:
        results.extend(docs_root.glob(glob))
    return results
