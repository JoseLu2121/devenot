"""A repository that uses devenot."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .config import CONFIG_NAME, Config
from .git import Git
from .notes import NoteStore


@dataclass(frozen=True)
class Project:
    git: Git

    @classmethod
    def discover(cls, start: Path | None = None) -> Project:
        return cls(Git.discover(start or Path.cwd()))

    @property
    def root(self) -> Path:
        return self.git.root

    @property
    def is_initialized(self) -> bool:
        return (self.root / CONFIG_NAME).exists()

    @cached_property
    def config(self) -> Config:
        return Config.load(self.root)

    @cached_property
    def notes(self) -> NoteStore:
        return NoteStore(self.git, self.config)
