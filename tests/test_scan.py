import os
import subprocess
from pathlib import Path

import pytest

from graveyard import git_utils, scan


def _git(cwd, *args, env=None):
    full_env = dict(os.environ)
    full_env.update(env or {})
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, env=full_env)


def make_repo(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.name", "tester")
    _git(tmp_path, "config", "user.email", "tester@example.com")
    return tmp_path


def commit_all(repo, date):
    _git(repo, "add", "-A")
    env = {
        "GIT_AUTHOR_DATE": date,
        "GIT_COMMITTER_DATE": date,
        "GIT_AUTHOR_NAME": "tester",
        "GIT_AUTHOR_EMAIL": "tester@example.com",
    }
    _git(repo, "commit", "-q", "-m", "c", env=env)


def test_finds_kinds_and_computes_age(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "a.py").write_text(
        "# TODO: 把这段重构掉\nx = 1\n# FIXME: 这里会崩\n# nothing here\n", encoding="utf-8"
    )
    commit_all(repo, "2020-01-01T00:00:00+08:00")

    graves = scan.scan(str(repo))
    kinds = {g.kind for g in graves}
    assert kinds == {"TODO", "FIXME"}
    todo = next(g for g in graves if g.kind == "TODO")
    assert todo.file == "a.py"
    assert todo.text == "把这段重构掉"
    assert todo.age_days() > 365


def test_uncommitted_todo_has_no_age(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    commit_all(repo, "2021-01-01T00:00:00+08:00")
    with open(repo / "a.py", "a", encoding="utf-8") as fh:
        fh.write("# HACK: 刚写下的\n")

    graves = scan.scan(str(repo))
    assert len(graves) == 1
    assert graves[0].author_ts is None
    assert graves[0].age_days() is None


def test_sorted_oldest_first(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "old.py").write_text("# TODO: 老家伙\n", encoding="utf-8")
    commit_all(repo, "2015-01-01T00:00:00+08:00")
    (repo / "new.py").write_text("# TODO: 新来的\n", encoding="utf-8")
    commit_all(repo, "2023-01-01T00:00:00+08:00")

    graves = scan.scan(str(repo))
    assert [g.file for g in graves] == ["old.py", "new.py"]


def test_id_survives_line_shift(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "a.py").write_text("x = 1\n# TODO: 别动我\n", encoding="utf-8")
    commit_all(repo, "2020-01-01T00:00:00+08:00")
    first = scan.scan(str(repo))[0].id

    (repo / "a.py").write_text("a = 1\nb = 2\nc = 3\nx = 1\n# TODO: 别动我\n", encoding="utf-8")
    commit_all(repo, "2020-02-01T00:00:00+08:00")
    second = scan.scan(str(repo))[0]
    assert second.id == first
    assert second.line == 5


def test_duplicate_todos_get_distinct_ids(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "a.py").write_text("# TODO: 一样的话\n# TODO: 一样的话\n", encoding="utf-8")
    commit_all(repo, "2020-01-01T00:00:00+08:00")

    graves = scan.scan(str(repo))
    assert len(graves) == 2
    assert len({g.id for g in graves}) == 2


def test_binary_and_big_files_are_skipped(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "blob.bin").write_bytes(b"\x00TODO: \xe4\xba\x8c\xe8\xbf\x9b\xe5\x88\xb6\n")
    (repo / "big.py").write_text("# TODO: " + "x" * (600 * 1024), encoding="utf-8")
    commit_all(repo, "2020-01-01T00:00:00+08:00")

    assert scan.scan(str(repo)) == []


def test_total_days(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "a.py").write_text("# TODO: 一\n# FIXME: 二\n", encoding="utf-8")
    commit_all(repo, "2020-01-01T00:00:00+08:00")
    graves = scan.scan(str(repo))
    assert scan.total_days(graves) >= 2 * 365


def test_blame_times_maps_lines(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "a.py").write_text("one\ntwo\n", encoding="utf-8")
    commit_all(repo, "2020-01-01T00:00:00+08:00")
    times = git_utils.blame_times("a.py", str(repo))
    assert set(times) == {1, 2}


def test_outside_repo_raises(tmp_path):
    with pytest.raises(git_utils.GitError):
        scan.scan(str(tmp_path))
