from __future__ import annotations

import os

import pytest

HOOKS = ("pre-commit", "commit-msg", "post-commit")


def hook_texts(repo, folder=".git/hooks"):
    return {name: (repo.root / folder / name).read_text() for name in HOOKS}


def install_hook(repo, name, text, mode=0o755):
    path = repo.write(f".git/hooks/{name}", text)
    path.chmod(mode)
    return path


def test_init_twice_changes_nothing(repo):
    config = repo.write(".devenot.toml", 'title = "Mine"\n')
    before = hook_texts(repo)
    assert repo.devenot("init").returncode == 0
    assert hook_texts(repo) == before
    assert config.read_text() == 'title = "Mine"\n'
    assert before["pre-commit"].count(">>> devenot >>>") == 1


def test_block_runs_before_an_existing_exit_0(bare_repo):
    install_hook(bare_repo, "pre-commit", "#!/bin/sh\necho mine > ran\nexit 0\n")
    bare_repo.devenot("init")
    bare_repo.devenot("init")
    note = bare_repo.new_note()
    bare_repo.stage()
    bare_repo.git("commit", "-qm", "fix: x")
    assert bare_repo.trailers() == [note]
    assert (bare_repo.root / "ran").exists()
    assert hook_texts(bare_repo)["pre-commit"].count(">>> devenot >>>") == 1


def test_errors_of_the_existing_hook_still_block(bare_repo):
    install_hook(bare_repo, "pre-commit", "#!/usr/bin/env bash\nexit 3\n")
    bare_repo.devenot("init")
    bare_repo.stage()
    assert bare_repo.run("git", "commit", "-qm", "x").returncode != 0
    assert bare_repo.commit_count() == 0


def test_only_the_block_is_replaced(repo):
    path = repo.root / ".git/hooks/pre-commit"
    current = path.read_text()
    old = current.replace("devenot hook pre-commit", "devenot old-call")
    path.write_text(old + "echo mine\n")
    repo.devenot("init")
    assert path.read_text() == current + "echo mine\n"


@pytest.mark.parametrize(
    ("text", "mode"),
    [("#!/usr/bin/env python3\nprint()\n", 0o755), ("#!/bin/sh\nexit 1\n", 0o644)],
)
def test_hooks_that_cannot_be_changed(bare_repo, text, mode):
    path = install_hook(bare_repo, "commit-msg", text, mode)
    result = bare_repo.devenot("init")
    assert result.returncode == 1
    assert 'devenot hook commit-msg "$@"' in result.stderr
    assert path.read_text() == text


def test_a_manual_call_is_accepted(bare_repo):
    text = "#!/usr/bin/fish\ndevenot hook commit-msg \"$@\"\n"
    path = install_hook(bare_repo, "commit-msg", text)
    assert bare_repo.devenot("init").returncode == 0
    assert path.read_text() == text


def test_custom_hooks_folder(bare_repo):
    bare_repo.git("config", "core.hooksPath", "my hooks")
    assert bare_repo.devenot("init").returncode == 0
    assert "devenot hook" in hook_texts(bare_repo, "my hooks")["pre-commit"]


def test_linked_worktree(started):
    started.git("worktree", "add", "-q", "../other", "-b", "other")
    worktree = type(started)(started.root.parent / "other", started.env)
    assert worktree.devenot("init").returncode == 0
    note = worktree.new_note()
    worktree.stage()
    worktree.git("commit", "-qm", "x")
    assert worktree.trailers() == [note]
    assert worktree.status() == ""


def test_without_devenot_in_the_path(repo, tmp_path):
    repo.new_note()
    repo.stage()
    tools = tmp_path / "bin"
    tools.mkdir()
    for name in ("git", "sh"):
        real = next(
            os.path.join(folder, name)
            for folder in repo.env["PATH"].split(os.pathsep)
            if os.path.exists(os.path.join(folder, name))
        )
        (tools / name).symlink_to(real)
    result = repo.run("git", "commit", "-qm", "x", PATH=str(tools))
    assert result.returncode == 0
    assert "not found in PATH" in result.stderr
    assert repo.trailers() == []


def test_shared_hooks_ignore_other_repositories(bare_repo):
    bare_repo.devenot("init")
    (bare_repo.root / ".devenot.toml").unlink()
    bare_repo.git("rm", "-q", "--cached", ".devenot.toml")
    bare_repo.stage()
    result = bare_repo.run("git", "commit", "-qm", "x")
    assert (result.returncode, result.stderr) == (0, "")


def test_old_git(bare_repo, tmp_path):
    fake = tmp_path / "old"
    fake.mkdir()
    script = fake / "git"
    script.write_text(
        '#!/bin/sh\ncase "$*" in *--version*) echo "git version 2.31.9";;\n'
        f'*) PATH="{bare_repo.env["PATH"]}" exec git "$@";; esac\n'
    )
    script.chmod(0o755)
    path = f"{fake}{os.pathsep}{bare_repo.env['PATH']}"
    result = bare_repo.devenot("init", PATH=path)
    assert result.returncode == 1
    assert "2.32" in result.stderr
    assert not (bare_repo.root / ".devenot.toml").exists()
