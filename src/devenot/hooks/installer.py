"""Installing the hooks next to whatever the user already has."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ..git import Git
from .handlers import HOOK_NAMES

_BEGIN = "# >>> devenot >>>"
_END = "# <<< devenot <<<"
_BLOCK = re.compile(f"^{re.escape(_BEGIN)}$.*?^{re.escape(_END)}$\n?", re.M | re.S)

_SHELLS = {"sh", "bash", "dash", "zsh", "ksh", "ash"}

_TEMPLATE = """\
{begin}
# Added by `devenot init`. Changes inside this block are lost when it runs again.
if command -v devenot >/dev/null 2>&1; then
  devenot hook {name} "$@" || {on_error}
else
  echo "devenot: not found in PATH, so this commit was not linked to a note." >&2
fi
{end}
"""


@dataclass(frozen=True)
class HookResult:
    """What happened with one hook. ``problem`` is empty if it is installed."""

    name: str
    path: Path
    problem: str = ""

    @property
    def manual_call(self) -> str:
        return f'devenot hook {self.name} "$@"'


class HookInstaller:
    def __init__(self, git: Git) -> None:
        # Respects core.hooksPath and linked worktrees.
        self.folder = git.git_path("hooks")

    def install(self) -> list[HookResult]:
        self.folder.mkdir(parents=True, exist_ok=True)
        return [self._install(name) for name in HOOK_NAMES]

    def _install(self, name: str) -> HookResult:
        path = self.folder / name
        result = HookResult(name, path)
        if not path.exists():
            _write(path, "#!/bin/sh\n" + _block(name))
            path.chmod(0o755)
            return result

        text = path.read_bytes().decode("utf-8", "surrogateescape")
        if result.manual_call in _BLOCK.sub("", text):
            return result  # The user followed our instructions.
        if not _is_shell_script(text):
            return HookResult(name, path, "it is not a shell script")
        if not path.stat().st_mode & 0o100:
            # Git ignores it. Making it executable would turn on the user's own code.
            return HookResult(name, path, "it is not executable, so Git ignores it")
        updated = _insert(text, _block(name))
        if updated != text:
            _write(path, updated)
        return result


def _block(name: str) -> str:
    # The commit already exists in post-commit, so there is nothing to stop.
    on_error = "true" if name == "post-commit" else "exit $?"
    return _TEMPLATE.format(begin=_BEGIN, end=_END, name=name, on_error=on_error)


def _insert(text: str, block: str) -> str:
    """Put the block first, right after the shebang.

    There it runs even if the existing hook ends with `exit 0` or `exec`, and the
    exit code of that hook is still the last word.
    """
    if _BLOCK.search(text):
        return _BLOCK.sub(lambda _: block, text, count=1)
    if not text.startswith("#!"):
        return block + text
    shebang, _, rest = text.partition("\n")
    return f"{shebang}\n{block}{rest}"


def _is_shell_script(text: str) -> bool:
    if "\0" in text:
        return False
    if not text.startswith("#!"):
        return True  # Git runs these with sh.
    words = text.partition("\n")[0].removeprefix("#!").split()
    names = [word.replace("\\", "/").rpartition("/")[2] for word in words]
    if names and names[0] == "env":
        names = [name for name in names[1:] if not name.startswith("-")]
    return bool(names) and names[0].removesuffix(".exe") in _SHELLS


def _write(path: Path, text: str) -> None:
    # Bytes, because line endings must be "\n" in every system.
    path.write_bytes(text.encode("utf-8", "surrogateescape"))
