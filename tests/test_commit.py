"""Linking notes through real commits."""

from __future__ import annotations

import pytest

EDITOR_TEMPLATE = "#!/bin/sh\n{}\n"


def editor(repo, script: str) -> str:
    """Create a program that Git uses as the message editor."""
    path = repo.root.parent / "editor"
    path.write_text(EDITOR_TEMPLATE.format(script))
    path.chmod(0o755)
    return str(path)


def note_files(note: str, *names: str) -> set[str]:
    return {f"docs/notes/{note}/{name}" for name in names}


def test_acceptance_example_in_a_new_repository(bare_repo):
    repo = bare_repo
    assert repo.devenot("init").returncode == 0
    note = repo.new_note("Slice lost its gradient")
    assert repo.devenot("new", "draw", "shared memory").returncode == 0
    repo.stage("src/tensor.cpp")
    result = repo.run("git", "commit", "-m", "fix: keep gradient link in slice")

    assert result.returncode == 0, result.stderr
    assert f"devenot: linked {note}" in result.stdout + result.stderr
    assert repo.message() == f"fix: keep gradient link in slice\n\nNote: {note}"
    assert repo.files() == {".devenot.toml", "src/tensor.cpp"} | note_files(
        note, "note.md", "shared-memory.excalidraw.svg"
    )
    assert repo.status() == ""
    assert repo.new_note("Next") == "002-next"


def test_normal_commit(started):
    note = started.new_note()
    started.devenot("new", "draw", "map")
    started.stage()
    started.git("commit", "-qm", "fix: x\n\nBody.\n\nRefs: #1")
    assert started.message() == f"fix: x\n\nBody.\n\nRefs: #1\nNote: {note}"
    assert started.files() == {"code.py"} | note_files(
        note, "note.md", "map.excalidraw.svg"
    )
    assert started.status() == ""


def test_commit_without_active_note_is_untouched(started):
    message = "fix: x\n\nBody --- with\n---\nodd lines"
    started.stage()
    result = started.run("git", "commit", "-qm", message)
    assert (result.returncode, result.stderr) == (0, "")
    assert started.message() == message
    assert started.files() == {"code.py"}


@pytest.mark.parametrize("args", [("-a",), ("--", "README.md")])
def test_commit_with_a_temporary_index(started, args):
    note = started.new_note()
    started.write("README.md", "changed\n")
    started.write("other.txt")
    started.git("add", "other.txt")
    started.git("commit", "-qm", "x", *args)
    assert started.trailers() == [note]
    assert note_files(note, "note.md") <= started.files()
    assert started.status() == ("" if args == ("-a",) else "A  other.txt\n")


@pytest.mark.parametrize("script", ["true", 'printf "" > "$1"'])
@pytest.mark.parametrize("args", [(), ("-v",)])
def test_empty_message_cancels(started, script, args):
    note = started.new_note()
    started.stage()
    result = started.run("git", "commit", *args, GIT_EDITOR=editor(started, script))
    assert result.returncode != 0
    assert started.commit_count() == 1
    assert note in started.devenot("status").stdout
    started.git("commit", "-qm", "again")
    assert started.trailers() == [note]
    assert started.status() == ""


def test_verbose_editor(started):
    note = started.new_note()
    started.stage()
    program = editor(started, '{ echo "fix: x"; cat "$1"; } > tmp; mv tmp "$1"')
    started.git("commit", "-qv", GIT_EDITOR=program)
    assert started.message() == f"fix: x\n\nNote: {note}"


@pytest.mark.parametrize("message", ["#12 fix", "fix: x\n\n---\ntext", "fix: x\n\n#1"])
def test_messages_that_look_like_something_else(started, message):
    note = started.new_note()
    started.stage()
    started.git("commit", "-qm", message)
    assert started.message() == f"{message}\n\nNote: {note}"


def test_nothing_staged_creates_no_commit(started):
    started.new_note()
    started.write("README.md", "changed\n")
    assert started.run("git", "commit", "-qm", "x").returncode != 0
    assert started.commit_count() == 1
    assert "docs/" in started.status()


def test_amend_does_not_repeat_the_trailer(started):
    note = started.new_note()
    started.stage()
    started.git("commit", "-qm", "x")
    started.stage("more.py")
    started.git("commit", "-q", "--amend", "--no-edit")
    assert started.trailers() == [note]


def test_amend_links_the_active_note(started):
    started.stage()
    started.git("commit", "-qm", "x")
    note = started.new_note()
    started.stage("more.py")
    started.git("commit", "-q", "--amend", "--no-edit")
    assert started.trailers() == [note]
    assert note_files(note, "note.md") <= started.files()
    assert started.status() == ""


def test_amend_with_only_the_note_staged(started):
    started.stage()
    started.git("commit", "-qm", "x")
    note = started.new_note()
    started.git("add", "docs/notes")
    started.git("commit", "-q", "--amend", "--no-edit")
    assert started.trailers() == [note]


def test_amend_with_nothing_staged_says_so(started):
    note = started.new_note()
    result = started.run("git", "commit", "-q", "--amend", "--no-edit")
    assert result.returncode == 0
    assert f"{note} is not in this commit" in result.stderr
    assert started.trailers() == []


@pytest.mark.parametrize("conflict", [False, True])
def test_merge_gets_no_trailer(started, conflict):
    started.git("switch", "-qc", "topic")
    linked = started.new_note("On topic")
    started.stage("code.py", "topic\n")
    started.git("commit", "-qm", "topic")
    started.git("switch", "-q", "main")
    started.stage("code.py" if conflict else "main.py", "main\n")
    started.git("commit", "-qm", "main")
    active = started.new_note("Still active")

    merge = started.run("git", "merge", "-q", "--no-edit", "topic")
    assert (merge.returncode != 0) == conflict, merge.stderr
    if conflict:
        started.stage("code.py", "both\n")
        started.git("commit", "-q", "--no-edit")
    assert len(started.git("log", "-1", "--format=%P").split()) == 2
    assert started.trailers() == []
    assert started.trailers("topic") == [linked]
    assert active in started.devenot("status").stdout
    assert started.status() == f"?? docs/notes/{active}/\n"


@pytest.mark.parametrize("command", ["rebase", "cherry-pick"])
def test_history_rewrites_keep_one_trailer(started, command):
    started.git("switch", "-qc", "topic")
    note = started.new_note()
    started.stage()
    started.git("commit", "-qm", "topic")
    started.git("switch", "-q", "main")
    started.stage("main.py")
    started.git("commit", "-qm", "main")
    if command == "rebase":
        started.git("rebase", "-q", "main", "topic")
    else:
        started.git("cherry-pick", "topic")
    assert started.trailers() == [note]
    assert started.status() == ""


def test_no_verify_leaves_the_note_alone(started):
    note = started.new_note()
    started.stage()
    started.git("commit", "-q", "--no-verify", "-m", "x")
    assert started.trailers() == []
    assert started.files() == {"code.py"}
    assert note in started.devenot("status").stdout
    assert started.status() == "?? docs/\n"


def test_blank_note_blocks(started):
    note = started.new_note(filled=False)
    started.devenot("new", "draw", "map")
    started.stage()
    result = started.run("git", "commit", "-qm", "x")
    assert result.returncode != 0
    assert f"docs/notes/{note}/note.md" in result.stderr
    assert started.commit_count() == 1


def test_several_active_notes_block(started):
    started.new_note("One")
    started.write("docs/notes/002-two/note.md")
    started.stage()
    result = started.run("git", "commit", "-qm", "x")
    assert result.returncode != 0
    assert "002-two" in result.stderr


def test_later_commit_can_name_the_note(started):
    note = started.new_note()
    started.stage()
    started.git("commit", "-qm", "x")
    started.stage("more.py")
    started.git("commit", "-qm", "y", "--trailer", f"Note: {note}")
    assert started.trailers() == [note]


def test_spaces_and_accents_from_a_subfolder(make_repo):
    repo = make_repo("mi código ñ")
    folder = repo.root / "sub carpeta"
    folder.mkdir()
    repo.write(".devenot.toml", 'notes_dir = "docs/mis notas é"\n')
    repo.git("add", ".devenot.toml")
    assert repo.devenot("init", cwd=folder).returncode == 0
    result = repo.devenot("new", "note", "Qué pasó aquí", cwd=folder)
    assert result.stdout == "../docs/mis notas é/001-que-paso-aqui/note.md\n"
    repo.fill((folder / result.stdout.strip()).parent)
    repo.devenot("new", "draw", "Año nuevo", cwd=folder)
    repo.write("sub carpeta/ñ.txt")
    repo.git("-C", str(folder), "add", "ñ.txt")
    repo.git("-C", str(folder), "commit", "-qm", "añade", "--", "ñ.txt")
    assert repo.trailers() == ["001-que-paso-aqui"]
    base = "docs/mis notas é/001-que-paso-aqui"
    assert repo.files() == {
        "sub carpeta/ñ.txt", f"{base}/note.md", f"{base}/ano-nuevo.excalidraw.svg",
    }  # fmt: skip
    assert repo.status() == "A  .devenot.toml\n"
