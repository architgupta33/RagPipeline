import pytest
from pathlib import Path
from git import GitCommandError, InvalidGitRepositoryError, Repo

from ragpipeline.ingestion.fetcher import clone_or_pull, get_changed_files


@pytest.fixture
def local_remote(tmp_path: Path) -> Path:
    """A bare-ish local git repo that acts as the remote."""
    remote_path = tmp_path / "remote"
    remote_path.mkdir()
    repo = Repo.init(remote_path)
    repo.config_writer().set_value("user", "name", "test").release()
    repo.config_writer().set_value("user", "email", "test@test.com").release()

    # Initial commit with a doc file
    docs = remote_path / "docs"
    docs.mkdir()
    (docs / "intro.md").write_text("# Intro")
    repo.index.add(["docs/intro.md"])
    repo.index.commit("initial commit")

    return remote_path


def test_clone_or_pull_clones_fresh(tmp_path: Path, local_remote: Path):
    dest = tmp_path / "clone"
    sha = clone_or_pull(str(local_remote), dest)

    assert dest.exists()
    assert (dest / "docs" / "intro.md").exists()
    assert len(sha) == 40


def test_clone_or_pull_pulls_existing(tmp_path: Path, local_remote: Path):
    dest = tmp_path / "clone"
    clone_or_pull(str(local_remote), dest)

    # Add a new commit to the remote
    remote_repo = Repo(local_remote)
    remote_repo.config_writer().set_value("user", "name", "test").release()
    remote_repo.config_writer().set_value("user", "email", "test@test.com").release()
    (local_remote / "docs" / "guide.md").write_text("# Guide")
    remote_repo.index.add(["docs/guide.md"])
    remote_repo.index.commit("add guide")

    sha = clone_or_pull(str(local_remote), dest)

    assert (dest / "docs" / "guide.md").exists()
    assert sha == str(remote_repo.head.commit.hexsha)


def test_clone_or_pull_returns_head_sha(tmp_path: Path, local_remote: Path):
    dest = tmp_path / "clone"
    sha = clone_or_pull(str(local_remote), dest)
    cloned_repo = Repo(dest)
    assert sha == str(cloned_repo.head.commit.hexsha)


def test_get_changed_files_since_sha(tmp_path: Path, local_remote: Path):
    dest = tmp_path / "clone"
    first_sha = clone_or_pull(str(local_remote), dest)

    # Add a second commit to the remote and pull
    remote_repo = Repo(local_remote)
    remote_repo.config_writer().set_value("user", "name", "test").release()
    remote_repo.config_writer().set_value("user", "email", "test@test.com").release()
    (local_remote / "docs" / "guide.md").write_text("# Guide")
    remote_repo.index.add(["docs/guide.md"])
    remote_repo.index.commit("add guide")
    clone_or_pull(str(local_remote), dest)

    changed = get_changed_files(dest, first_sha, docs_path="docs", file_globs=["**/*.md"])

    assert any(p.name == "guide.md" for p in changed)
    assert not any(p.name == "intro.md" for p in changed)


def test_get_changed_files_no_sha_returns_all(tmp_path: Path, local_remote: Path):
    dest = tmp_path / "clone"
    clone_or_pull(str(local_remote), dest)

    files = get_changed_files(dest, since_sha=None, docs_path="docs", file_globs=["**/*.md"])

    assert any(p.name == "intro.md" for p in files)


def test_get_changed_files_respects_globs(tmp_path: Path, local_remote: Path):
    dest = tmp_path / "clone"
    first_sha = clone_or_pull(str(local_remote), dest)

    # Add a .rst file and a .md file
    remote_repo = Repo(local_remote)
    remote_repo.config_writer().set_value("user", "name", "test").release()
    remote_repo.config_writer().set_value("user", "email", "test@test.com").release()
    (local_remote / "docs" / "ref.rst").write_text("Reference")
    (local_remote / "docs" / "guide.md").write_text("# Guide")
    remote_repo.index.add(["docs/ref.rst", "docs/guide.md"])
    remote_repo.index.commit("add rst and md")
    clone_or_pull(str(local_remote), dest)

    changed = get_changed_files(dest, first_sha, docs_path="docs", file_globs=["**/*.md"])

    names = [p.name for p in changed]
    assert "guide.md" in names
    assert "ref.rst" not in names


def test_clone_or_pull_invalid_git_repo(tmp_path: Path):
    dest = tmp_path / "not_a_repo"
    dest.mkdir()
    (dest / ".git").mkdir()  # exists but not a real git repo
    with pytest.raises(InvalidGitRepositoryError):
        clone_or_pull("unused", dest)


def test_clone_or_pull_bad_remote(tmp_path: Path):
    dest = tmp_path / "clone"
    with pytest.raises(GitCommandError):
        clone_or_pull("/nonexistent/remote", dest)


def test_get_changed_files_invalid_repo(tmp_path: Path):
    not_a_repo = tmp_path / "nope"
    not_a_repo.mkdir()
    with pytest.raises(InvalidGitRepositoryError):
        get_changed_files(not_a_repo, "abc123", docs_path="docs", file_globs=["**/*.md"])


def test_get_changed_files_bad_sha(tmp_path: Path, local_remote: Path):
    dest = tmp_path / "clone"
    clone_or_pull(str(local_remote), dest)
    with pytest.raises(ValueError, match="Could not resolve SHA"):
        get_changed_files(dest, "deadbeef" * 5, docs_path="docs", file_globs=["**/*.md"])
