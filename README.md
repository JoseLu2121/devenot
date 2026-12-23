# devenot

Write a note, with drawings, while you work on a change. devenot links it to the
commit by itself, so anyone who reads the history can see that you understand what
you changed.

- **You write the notes.** Nothing is generated, completed or summarised by AI.
- **Everything lives in Git.** No server, accounts or database. If you uninstall
  devenot, you keep your Markdown, your drawings and your history.
- **Your work is never lost.** No command deletes or overwrites a note or a drawing.
- **It stays out of the way.** A commit without an active note works as usual.

## Install

You need Python 3.11+ and Git 2.32+. devenot is not on PyPI yet, so install it from
a copy of this repository:

```bash
pipx install /path/to/devenot
```

## Use

```bash
devenot init
devenot new note "Slice lost its gradient"
devenot new draw "shared memory"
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
| `devenot new note "Title"` | Creates `docs/notes/NNN-title/note.md`. `--open` opens it with `$VISUAL` or `$EDITOR`. |
| `devenot new draw "name"` | Adds a drawing to the active note. `--from PATH` copies an `.svg` or `.png`. `--open` opens it with `code`. |
| `devenot status` | Shows the active note, its drawings and its empty sections. |
| `devenot check` | Finds broken links between commits, notes and images. Made for CI, where it needs the full history (`fetch-depth: 0`). |

Drawings are `.excalidraw.svg` files. The
[Excalidraw extension](https://marketplace.visualstudio.com/items?itemName=pomdtr.excalidraw-editor)
for VS Code edits them, and GitHub shows them as normal images.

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

## Configuration

`.devenot.toml`, which you should commit:

```toml
notes_dir = "docs/notes"
title = "Engineering notes"
branch = "main"
```

## Development

```bash
uv sync
uv run pytest
```

## License

MIT
