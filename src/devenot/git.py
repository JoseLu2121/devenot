"""A thin wrapper over the git executable. No other module runs git."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

from .errors import DevenotError

#: Files or folders that exist in the Git directory during a multi-step operation.
_OPERATION_MARKERS = (
    "MERGE_HEAD",
    "CHERRY_PICK_HEAD",
    "REVERT_HEAD",
    "rebase-merge",
    "rebase-apply",
)


class GitError(DevenotError):
    """A git command failed unexpectedly."""


@dataclass(frozen=True)
class Git:
    """Runs git from the top folder of one working tree."""

    root: Path
    env: Mapping[str, str] = field(default_factory=lambda: dict(os.environ), repr=False)
    #: Keeps a Ctrl+C in the terminal from reaching the git processes.
    detached: bool = False

    @classmethod
    def discover(cls, start: Path) -> Git:
        """Find the working tree that contains ``start``."""
        result = cls(start)._run("rev-parse", "--show-toplevel")
        if result.returncode != 0:
            raise DevenotError(
                "this folder is not inside a Git working tree; run `git init` first."
            )
        return cls(Path(_line(_decode(result.stdout))))

    # Running commands

    def output(self, *args: str, stdin: str = "") -> str:
        """Return stdout, or raise ``GitError`` if the command fails."""
        result = self._run(*args, stdin=stdin)
        if result.returncode != 0:
            detail = _decode(result.stderr).strip() or f"exit code {result.returncode}"
            raise GitError(f"`git {' '.join(args)}` failed: {detail}")
        return _decode(result.stdout)

    def succeeds(self, *args: str) -> bool:
        """Tell whether the command exits with code 0."""
        return self._run(*args).returncode == 0

    def _run(self, *args: str, stdin: str = "") -> subprocess.CompletedProcess[bytes]:
        try:
            return subprocess.run(
                ["git", "--literal-pathspecs", *args],
                cwd=self.root,
                env=dict(self.env),
                input=stdin.encode("utf-8", "surrogateescape"),
                capture_output=True,
                start_new_session=self.detached,
                check=False,
            )
        except FileNotFoundError as error:
            raise DevenotError(
                "git was not found; install Git and add it to your PATH."
            ) from error

    # Variants of this object

    def with_real_index(self) -> Git:
        """Ignore the temporary index that Git uses while it runs some hooks."""
        env = {key: value for key, value in self.env.items() if key != "GIT_INDEX_FILE"}
        return replace(self, env=env)

    def in_background(self) -> Git:
        """Run next to the user's own git, without taking locks it may need."""
        env = {**self.env, "GIT_OPTIONAL_LOCKS": "0"}
        return replace(self, env=env, detached=True)

    # Questions about the repository

    def version(self) -> tuple[int, int]:
        text = self.output("--version")
        match = re.search(r"(\d+)\.(\d+)", text)
        if match is None:
            raise GitError(f"cannot read the Git version from {text.strip()!r}.")
        return int(match[1]), int(match[2])

    def git_path(self, name: str) -> Path:
        """Locate a file of the Git directory, whatever the worktree or config."""
        return self.root / _line(self.output("rev-parse", "--git-path", name))

    def has_commits(self) -> bool:
        return self.succeeds("rev-parse", "--quiet", "--verify", "HEAD")

    def is_shallow(self) -> bool:
        return self.output("rev-parse", "--is-shallow-repository").strip() == "true"

    def operation_in_progress(self) -> bool:
        """Is there an unfinished merge, rebase, cherry-pick or revert?"""
        return any(self.git_path(name).exists() for name in _OPERATION_MARKERS)

    def remote_url(self, name: str) -> str | None:
        if not self.succeeds("remote", "get-url", name):
            return None
        return _line(self.output("remote", "get-url", name))

    def files_in_head(self, folder: str) -> list[str]:
        """List the committed files under ``folder``, relative to it."""
        tree = f"HEAD:{folder}"
        if not self.succeeds("rev-parse", "--quiet", "--verify", tree):
            return []
        return _split_nul(self.output("ls-tree", "-r", "-z", "--name-only", tree))

    # The index

    def has_staged_changes(self) -> bool:
        return not self.succeeds("diff", "--cached", "--quiet")

    def is_in_index(self, path: str) -> bool:
        return bool(self.output("ls-files", "-z", "--", path))

    def unstaged_files(self, folder: str) -> list[str]:
        """List the files that `git add` would still change, new ones included."""
        out = self.output(
            "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all",
            "--", folder,
        )  # fmt: skip
        # Each entry is "XY path", where Y compares the file with the index.
        return [entry[3:] for entry in _split_nul(out) if entry[1] != " "]

    def add(self, path: str) -> None:
        self.output("add", "--", path)


def _decode(data: bytes) -> str:
    # Paths may hold any byte, so keep the ones that are not valid text.
    return data.decode("utf-8", "surrogateescape")


def _line(text: str) -> str:
    """Drop only the line ending, because a path may end in a space."""
    return text.removesuffix("\n").removesuffix("\r")


def _split_nul(text: str) -> list[str]:
    return [item for item in text.split("\0") if item]
