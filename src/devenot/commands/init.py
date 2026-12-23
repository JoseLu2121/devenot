"""``devenot init``."""

from __future__ import annotations

from argparse import Namespace

from ..config import CONFIG_NAME, DEFAULT_CONFIG
from ..errors import DevenotError
from ..git import Git
from ..hooks.installer import HookInstaller
from ..project import Project
from .base import Command, display_path, warn

MINIMUM_GIT = (2, 32)


class InitCommand(Command):
    name = "init"
    help = "set up this repository; run it again after every clone"

    def run(self, args: Namespace) -> int:
        project = Project.discover()
        self._check_version(project.git)
        self._create_config(project)
        project.notes.folder.mkdir(parents=True, exist_ok=True)
        return self._install_hooks(project.git)

    @staticmethod
    def _check_version(git: Git) -> None:
        version = git.version()
        if version < MINIMUM_GIT:
            raise DevenotError(
                "devenot needs Git {}.{} or later and this is {}.{}; "
                "update Git.".format(*MINIMUM_GIT, *version)
            )

    @staticmethod
    def _create_config(project: Project) -> None:
        if project.is_initialized:
            return
        path = project.root / CONFIG_NAME
        with path.open("x", encoding="utf-8") as file:
            file.write(DEFAULT_CONFIG)
        # Everyone needs this file, so it goes into the next commit.
        project.git.add(CONFIG_NAME)
        print(f"Created and staged {display_path(path)}")

    @staticmethod
    def _install_hooks(git: Git) -> int:
        installer = HookInstaller(git)
        results = installer.install()
        failed = [result for result in results if result.problem]
        for result in failed:
            warn(
                f"{display_path(result.path)} was not changed because "
                f"{result.problem}; make it run `{result.manual_call}`."
            )
        if failed:
            return 1
        print(f"Hooks are ready in {display_path(installer.folder)}")
        return 0
