import json
import os
import subprocess

import pytest

from graveyard import cli


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.name", "tester")
    _git(tmp_path, "config", "user.email", "tester@example.com")
    (tmp_path / "app.py").write_text(
        "# TODO: 老了\n# FIXME: 也要死了\n# TODO: 新的\n", encoding="utf-8"
    )
    _git(tmp_path, "add", "-A")
    subprocess.run(
        ["git", "commit", "-q", "-m", "init"],
        cwd=str(tmp_path),
        check=True,
        capture_output=True,
        env={**os.environ, "GIT_AUTHOR_DATE": "2021-06-01T00:00:00+08:00",
             "GIT_COMMITTER_DATE": "2021-06-01T00:00:00+08:00"},
    )
    return tmp_path


def test_init_creates_state(repo, capsys):
    assert cli.main(["--repo", str(repo), "init"]) == 0
    assert (repo / ".graveyard" / "graveyard.json").exists()
    data = json.loads((repo / ".graveyard" / "graveyard.json").read_text(encoding="utf-8"))
    assert data["buried"] == {}


def test_status_default(repo, capsys):
    assert cli.main(["--repo", str(repo)]) == 0
    out = capsys.readouterr().out
    assert "3 座待葬" in out
    assert "TODO" in out


def test_json_payload(repo, capsys):
    assert cli.main(["--repo", str(repo), "json", "--pretty"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["count"] == 3
    assert payload["total_days"] > 0
    assert payload["graves"][0]["id"]


def test_bury_and_resurrect(repo, capsys):
    assert cli.main(["--repo", str(repo), "bury", "#1"]) == 0
    out = capsys.readouterr().out
    assert "已安葬" in out

    assert cli.main(["--repo", str(repo), "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["count"] == 2
    assert payload["buried_count"] == 1

    assert cli.main(["--repo", str(repo), "list", "--all", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload["graves"]) == 3

    assert cli.main(["--repo", str(repo), "resurrect", "1"]) == 0
    capsys.readouterr()
    assert cli.main(["--repo", str(repo), "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["count"] == 3


def test_bury_unknown_target(repo, capsys):
    assert cli.main(["--repo", str(repo), "bury", "#9"]) == 1
    assert "没有 #9" in capsys.readouterr().err


def test_list_filter_by_kind(repo, capsys):
    assert cli.main(["--repo", str(repo), "list", "--kind", "fixme"]) == 0
    out = capsys.readouterr().out
    assert "FIXME" in out
    assert "TODO" not in out


def test_card_writes_svg(repo, capsys):
    assert cli.main(["--repo", str(repo), "card", "-o", "graveyard.svg"]) == 0
    svg = (repo / "graveyard.svg").read_text(encoding="utf-8")
    assert svg.startswith("<svg")
    assert "RIP" in svg
    assert "3" in svg


def test_hook_install_and_uninstall(repo, capsys):
    hooks = repo / ".git" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    (hooks / "post-commit").write_text("#!/bin/sh\necho existing\n", encoding="utf-8")

    assert cli.main(["--repo", str(repo), "init", "--hook"]) == 0
    assert cli.HOOK_MARKER in (hooks / "post-commit").read_text(encoding="utf-8")
    assert (hooks / "post-commit.graveyard.bak").exists()

    assert cli.main(["--repo", str(repo), "hook", "--uninstall"]) == 0
    assert "echo existing" in (hooks / "post-commit").read_text(encoding="utf-8")


def test_foreign_hook_is_not_removed(repo, capsys):
    hooks = repo / ".git" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    (hooks / "post-commit").write_text("#!/bin/sh\necho someone else\n", encoding="utf-8")
    assert cli.main(["--repo", str(repo), "hook", "--uninstall"]) == 1


def test_note(repo, capsys):
    assert cli.main(["--repo", str(repo), "note"]) == 0
    out = capsys.readouterr().out
    assert "墓园" in out
    assert "座待葬" in out


def test_version(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--version"])


def test_flags_after_subcommand(repo, capsys):
    assert cli.main(["--repo", str(repo), "list", "--no-color", "--kind", "TODO"]) == 0
    out = capsys.readouterr().out
    assert "TODO" in out and "FIXME" not in out


def test_ignore_glob(repo, capsys):
    (repo / "docs.md").write_text("# TODO: 文档里的不算\n", encoding="utf-8")
    _git(repo, "add", "-A")
    subprocess.run(["git", "commit", "-q", "-m", "docs"], cwd=str(repo), check=True, capture_output=True)
    assert cli.main(["--repo", str(repo), "init", "--ignore", "*.md"]) == 0
    capsys.readouterr()
    assert cli.main(["--repo", str(repo), "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert all(g["file"] != "docs.md" for g in payload["graves"])
    assert payload["count"] == 3
