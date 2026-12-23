from __future__ import annotations

import json
import re

import pytest

from devenot.recording.log import ProcessEvent, ProcessLog
from devenot.site.github import GitHubRepository

NOTE = "docs/notes/001-one"


@pytest.fixture
def site(started):
    """A repository with one linked note. Call it to build and read a page."""
    started.git("remote", "add", "origin", "git@github.com:me/my.repo.git")
    started.new_note("One")
    started.devenot("new", "draw", "map")
    started.stage("src/a.py")
    started.git("commit", "-qm", "fix: <script>alert(1)</script> & co")
    return started


def build(repo, page="index.html") -> str:
    result = repo.devenot("build")
    assert result.returncode == 0, result.stderr
    assert result.stdout == "_site/index.html\n"
    return (repo.root / "_site" / page).read_text(encoding="utf-8")


def note_page(repo) -> str:
    return build(repo, "notes/001-one/index.html")


@pytest.mark.parametrize(
    "url",
    [
        "git@github.com:me/my.repo.git",
        "https://github.com/me/my.repo",
        "https://user:secret@github.com/me/my.repo.git",
        "ssh://git@github.com/me/my.repo.git",
    ],
)
def test_github_remotes(url):
    github = GitHubRepository.from_remote(url, "main")
    assert github.url == "https://github.com/me/my.repo"
    assert github.file_url("a b/ñ.py").endswith("/blob/main/a%20b/%C3%B1.py")


@pytest.mark.parametrize(
    "url", [None, "", "https://gitlab.com/a/b", "https://evil.com/github.com/a/b"]
)
def test_other_remotes(url):
    assert GitHubRepository.from_remote(url, "main") is None


def test_index(site):
    html = build(site)
    full_hash = site.git("rev-parse", "HEAD").strip()
    assert "2 commits, 1 with a note" in html
    assert html.count('class="linked"') == 1
    assert 'href="notes/001-one/index.html"' in html
    assert f'href="https://github.com/me/my.repo/commit/{full_hash}"' in html
    assert "<script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; co" in html
    assert not re.search(r'(?:href|src)="/', html)
    assert site.status() == ""


def test_other_hosts_show_the_hash_without_link(site):
    site.git("remote", "set-url", "origin", "https://gitlab.com/me/repo")
    html = build(site)
    assert f"<code>{site.git('rev-parse', 'HEAD')[:7]}</code>" in html
    assert "gitlab" not in html
    assert "/commit/" not in html


def test_note_page(site):
    site.write("logo ñ.png", "logo")
    site.write(
        f"{NOTE}/note.md",
        "# One & <b>two</b>\n<!-- hidden -->\n<script>x</script>\n\n"
        "[bad](javascript:alert(1)) [code](../../../src/a.py) [web](https://a.b/c)\n\n"
        "![logo](</logo ñ.png>) ![out](../../../../secret.png)\n",
    )
    site.write("../secret.png", "secret")
    html = note_page(site)
    assert "One &amp; &lt;b&gt;two&lt;/b&gt;" in html
    assert "hidden" not in html
    assert "<script>" not in html
    assert 'href="javascript' not in html
    assert 'href="https://github.com/me/my.repo/blob/main/src/a.py"' in html
    assert 'href="https://a.b/c"' in html
    assert 'src="../../files/logo%20%C3%B1.png"' in html
    assert (site.root / "_site/files/logo ñ.png").read_text() == "logo"
    assert not list((site.root / "_site").rglob("secret.png"))
    assert "More drawings" in html
    assert (site.root / "_site/files" / NOTE / "map.excalidraw.svg").is_file()
    assert "How it was written" not in html


def test_links_between_notes(site):
    site.write("docs/notes/002-two/note.md", "[one](../001-one/note.md)")
    html = build(site, "notes/002-two/index.html")
    assert 'href="../001-one/index.html"' in html
    assert "Not committed yet" in html


def test_squashed_trailer_uses_the_commit_that_added_the_note(site):
    site.git("commit", "-q", "--amend", "-m", "squash\n\nNote: 001-one\n\n* more\n\ntext")
    assert site.trailers() == []
    assert "1 with a note" in build(site)


def test_process_and_replay(site):
    folder = site.root / NOTE
    site.write(f"{NOTE}/replay/001-00001-note.md", "</script><b>draft</b>")
    site.write("private.md", "private text")
    log = ProcessLog(folder)
    base = {"session": 1, "size": 5, "added": 800, "removed": 0}
    log.append(
        [
            ProcessEvent(
                t=3, file="note.md", copy="replay/001-00001-note.md", **base
            ),
            ProcessEvent(t=4, file="note.md", copy="replay/../note.md", **base),
            ProcessEvent(t=5, file="note.md", copy="../../../private.md", **base),
        ]
    )
    html = note_page(site)
    assert "largest single change" in html
    assert "private text" not in html
    data = re.search(r'<script type="application/json">(.*?)</script>', html, re.S)
    (frame,) = json.loads(data[1])
    assert frame["text"] == "</script><b>draft</b>"


def test_replaces_its_own_folder_but_no_other(site):
    build(site)
    old = site.write("_site/old.html")
    build(site)
    assert not old.exists()

    site.write("mine/file.txt")
    result = site.devenot("build", "--output", "mine")
    assert result.returncode == 1
    assert "--output" in result.stderr
    assert (site.root / "mine/file.txt").exists()


def test_a_fresh_clone_needs_no_init(site):
    """Someone who only wants to read the notes clones and builds."""
    site.git("clone", "-q", ".", "../clone")
    clone = type(site)(site.root.parent / "clone", site.env)
    browser = clone.write("../browser", '#!/bin/sh\necho "$1" > opened\n')
    browser.chmod(0o755)
    result = clone.devenot("build", "--open", BROWSER=f"{browser} %s")
    assert result.returncode == 0, result.stderr
    page = clone.root.resolve() / "_site/index.html"
    assert (clone.root / "opened").read_text().strip() == page.as_uri()
    assert "1 with a note" in page.read_text(encoding="utf-8")


def test_repository_without_commits(repo):
    assert "0 commits" in build(repo)
