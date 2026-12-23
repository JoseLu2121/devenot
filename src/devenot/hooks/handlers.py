"""What each hook does. Without an active note, none of them changes anything."""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from ..errors import DevenotError
from ..history import History
from ..project import Project
from ..trailers import CommitMessage


class HookHandlers:
    """The hooks of one repository, by name."""

    def __init__(self, project: Project) -> None:
        self._project = project
        self._git = project.git
        self._handlers: dict[str, Callable[[Sequence[str]], None]] = {
            "pre-commit": self._pre_commit,
            "commit-msg": self._commit_msg,
            "post-commit": self._post_commit,
        }

    def run(self, name: str, args: Sequence[str]) -> None:
        # Hooks can be shared by many repositories, or outlive the configuration.
        if not self._project.is_initialized or self._git.operation_in_progress():
            return
        self._handlers[name](args)

    def _pre_commit(self, args: Sequence[str]) -> None:
        """Add the active note to the commit."""
        notes = self._project.notes
        # An empty index has to stay empty, so that Git still refuses the commit.
        if not notes.all_active() or not self._git.has_staged_changes():
            return
        note = notes.active()
        if note is None:
            return
        if note.document.is_blank:
            raise DevenotError(
                f"{note.git_path} is still empty; write in at least one section, or "
                "use `git commit --no-verify` to commit without it."
            )
        self._git.add(note.git_folder)

    def _commit_msg(self, args: Sequence[str]) -> None:
        """Add the trailer to the message.

        This is not done in ``prepare-commit-msg`` because it runs before the
        editor: the message would never be empty, and that is how people cancel.
        """
        note = self._project.notes.active()
        if note is None:
            return
        # Git sets this editor to tell the hooks that it is not opening one.
        edited = self._git.env.get("GIT_EDITOR") != ":"
        message = CommitMessage(self._git, Path(args[0]).absolute(), edited=edited)
        if message.is_empty():
            return
        if not self._git.is_in_index(note.git_path):
            print(
                f"devenot: {note.id} is not in this commit, so it is still active.",
                file=sys.stderr,
            )
            return
        message.link(note.id.text)

    def _post_commit(self, args: Sequence[str]) -> None:
        """Bring the real index up to date and report the link.

        `git commit -- file` works on a temporary index. Without this, the note
        that was just committed would look deleted in the real one.
        """
        git = self._git.with_real_index()
        commit = History(git).commits(limit=1)[0]
        for note_id in commit.note_ids:
            note = self._project.notes.find(note_id)
            if note is not None:
                git.add(note.git_folder)
                print(f"devenot: linked {note_id}")


HOOK_NAMES = ("pre-commit", "commit-msg", "post-commit")
