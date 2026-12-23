"""The ``.devenot.toml`` file."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .errors import DevenotError

CONFIG_NAME = ".devenot.toml"

DEFAULT_CONFIG = """\
notes_dir = "docs/notes"
title = "Engineering notes"
branch = "main"
"""


@dataclass(frozen=True)
class Config:
    notes_dir: str = "docs/notes"
    title: str = "Engineering notes"
    branch: str = "main"

    @classmethod
    def load(cls, root: Path) -> Config:
        """Read the configuration of the repository at ``root``."""
        path = root / CONFIG_NAME
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise DevenotError(
                f"{CONFIG_NAME} was not found; run `devenot init` first."
            ) from error
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
            raise DevenotError(f"fix {CONFIG_NAME}, it is not valid: {error}") from error

        values = {}
        for key in ("notes_dir", "title", "branch"):
            value = data.get(key, getattr(cls, key))
            if not isinstance(value, str) or not value.strip():
                raise DevenotError(f"fix {CONFIG_NAME}: `{key}` must be some text.")
            values[key] = value
        values["notes_dir"] = _inside_repository(values["notes_dir"])
        return cls(**values)


def _inside_repository(folder: str) -> str:
    path = PurePosixPath(folder)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise DevenotError(
            f"fix {CONFIG_NAME}: `notes_dir` must be a folder inside the repository."
        )
    return path.as_posix()
