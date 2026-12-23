"""Links to GitHub, worked out from the URL of the remote."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote

#: HTTPS (maybe with credentials, which are left out), SSH and the short SSH form.
_REMOTE = re.compile(
    r"(?:(?:https?|ssh|git)://(?:[^@/]+@)?github\.com(?::\d+)?/|(?:[^@/]+@)?github\.com:/?)"
    r"(?P<owner>[\w.-]+)/(?P<name>[\w.-]+?)(?:\.git)?/?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class GitHubRepository:
    owner: str
    name: str
    branch: str

    @classmethod
    def from_remote(cls, url: str | None, branch: str) -> GitHubRepository | None:
        match = _REMOTE.fullmatch(url or "")
        return cls(match["owner"], match["name"], branch) if match else None

    @property
    def url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}"

    def commit_url(self, commit_hash: str) -> str:
        return f"{self.url}/commit/{commit_hash}"

    def file_url(self, path: str) -> str:
        return f"{self.url}/blob/{quote(self.branch)}/{quote(path)}"
