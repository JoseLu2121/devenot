<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.png">
    <img src="assets/logo-light.png" alt="devenot" width="360">
  </picture>
</h1>

Write a note, with drawings, while you work on a change. devenot links it to the
commit by itself, so anyone who reads the history can see that you understand what
you changed.

- **You write the notes.** Nothing is generated, completed or summarised by AI.
- **Everything lives in Git.** No server, accounts or database. If you uninstall
  devenot, you keep your Markdown, your drawings and your history.
- **Your work is never lost.** No command deletes or overwrites a note, and the drawings
  that you delete in the editor go to a trash folder.
- **It stays out of the way.** A commit without an active note works as usual.

See [an example note](docs/notes/001-example-note/note.md) from this repository.

## Read the notes of a project

You don't need to install anything: open `docs/notes` in GitHub, which shows the text
and the drawings.

To see them next to the history, clone the project and run this inside it. It needs
[uv](https://docs.astral.sh/uv/), and it does not need `devenot init`:

```bash
uvx --from "devenot[site] @ git+https://github.com/JoseLu2121/Devenot" devenot build --open
```

If devenot is already installed, `devenot build --open` is enough.

## Install

You need Python 3.11+ and Git 2.32+. devenot is not on PyPI yet, so install it from
GitHub:

```bash
pipx install git+https://github.com/JoseLu2121/Devenot
```

## Use

```bash
devenot init                 # once per clone
devenot open                 # write and draw in the browser
git add src/tensor.cpp
git commit -m "fix: keep gradient link in slice"
```

Write in the note before you commit. The commit then includes the note and its
drawings, and its message ends with `Note: 001-slice-lost-its-gradient`.

**Run `devenot init` after every `git clone`.** Git does not copy hooks, so each
person has to do it once per clone.

## Commands

| Command | What it does |
| --- | --- |
| `devenot init` | Creates `.devenot.toml` and installs the hooks. Safe to repeat. |
| `devenot open [ID]` | Opens the active note in the browser, or starts one. With an ID or its number, such as `devenot open 1`, opens that note. |
| `devenot new note "Title"` | Creates `docs/notes/NNN-title/note.md`. `--open` opens it with `$VISUAL` or `$EDITOR`. |
| `devenot new draw "name"` | Adds a drawing to the active note. `--from PATH` copies an `.svg` or `.png`. `--open` opens it with `code`. |
| `devenot status` | Shows the active note, its drawings and its empty sections. |
| `devenot check` | Finds broken links between commits, notes and images. Made for CI, where it needs the full history (`fetch-depth: 0`). |
| `devenot record` | Logs how the active note changes. Optional, see below. |
| `devenot process [ID]` | Summarises that log. |
| `devenot build` | Generates a website in `_site/`. `--open` opens it with your browser. `--output FOLDER` changes the folder. |

Drawings are `.excalidraw.svg` files. The
[Excalidraw extension](https://marketplace.visualstudio.com/items?itemName=pomdtr.excalidraw-editor)
for VS Code edits them, and GitHub shows them as normal images.

## Write in the browser

`devenot open` shows your note. If there is no active note, it asks for a title; if
there is one, you continue with it. `devenot new --open` does the same.

- **One canvas for each note.** *New canvas* opens Excalidraw next to the text and
  links the drawing in the note. The link is what counts: if you delete it, the canvas
  goes away, and if you undo that, it comes back. *Delete canvas* deletes the link.
- **Deleted drawings are not lost.** They go to `.git/devenot-trash/`.

- **It saves by itself**, less than a second after you stop and at least every five
  seconds. It writes the same `note.md` and `.excalidraw.svg` files as always. Saving
  is not committing: you still run `git commit`.
- **It works offline.** The page comes from your own computer, no other can open it,
  and it cannot contact any other server.
- **It does not overwrite other programs.** If the file changed somewhere else, it asks
  which version to keep.
- **It leaves the terminal free.** The editor runs in the background and stops by
  itself a few seconds after you close the page.

If you prefer your own editor, use `devenot new note` and `devenot new draw`.

## The active note

The active note is the one that no commit contains yet. There is only one at a time,
and Git is the only place where devenot looks. If you cancel a commit, the note is
still active; once the commit exists, you can start the next note.

A commit is blocked if every section of the active note is empty, or if there are
several active notes. A half-written note is fine.

### Commit without the note

```bash
git commit --no-verify
```

The note is left out and stays active. This also skips any other `pre-commit` and
`commit-msg` hooks you have.

### Other cases

- **More commits for the same note:** the first one is linked by itself. For the
  rest, use `git commit --trailer "Note: 001-slice-lost-its-gradient"`.
- **Add the note to the last commit:** `git add docs/notes`, then
  `git commit --amend`. If nothing is staged, the amended commit has no note.
- **Merge, rebase, cherry-pick and revert:** devenot does nothing during them.
- **You already have hooks:** `devenot init` keeps them and adds its own block. If a
  hook is not a shell script, `init` tells you which line to add.
- **Two branches with the same number:** `devenot check` reports it. Before you merge
  the second branch, rename its folder and amend the trailer of its commit.

## Show how you wrote it

```bash
devenot record
```

Leave it running in a terminal while you write. It ends when you commit the note or
press Ctrl+C, and you can start it again. It adds a line to `process.jsonl`, in the
folder of the note, each time you save the note or a drawing, and the commit
includes that file. `devenot process` shows the summary.

**This is evidence, not proof.** The file can be faked, and anyone can type a text
that an AI wrote. That is why devenot never says "written by a human", gives no
score or badge, and never blocks a commit because of this log. The summary has only
facts. A large change, for example, may be a paste, a late save or a change of
branch.

What to expect:

- It sees saved files, not keys. Turn on autosave for more detail. Any writing speed
  you work out from it is approximate.
- It only reads the note and its drawings. It never captures keys, the screen, the
  clipboard or other programs.
- It stores the seconds since you started, never the date or time, and only how much
  you deleted, never the text.

`devenot record --replay` also keeps a copy of every version, to show a timelapse on
the website. **Whatever you delete is then published too.**

## Publish a website

`devenot build` writes static HTML: a timeline with every commit, and a page for each
note with its drawings, its commits and, if you recorded it, how it was written.
It needs one more package:

```bash
pipx install "devenot[site] @ git+https://github.com/JoseLu2121/Devenot"
```

To publish it in GitHub Pages on every push, copy
[`examples/github-pages.yml`](examples/github-pages.yml) to `.github/workflows/`.
Commits link to GitHub if that is where `origin` points; otherwise, the page shows
only their hash.

## Configuration

`.devenot.toml`, which you should commit:

```toml
notes_dir = "docs/notes"
title = "Engineering notes"
branch = "main"
```

`title` is the name of the website. `branch` is where its links to files lead.

## Development

```bash
uv sync
uv run pytest
```

The browser editor is in `frontend/`. Its bundle is committed, so that nobody needs Node
to install devenot. After changing it:

```bash
cd frontend && npm ci && npm run build
```

## License

MIT
