from __future__ import annotations

import pytest

from devenot.config import CONFIG_NAME, DEFAULT_CONFIG, Config
from devenot.errors import DevenotError


def load(tmp_path, text):
    (tmp_path / CONFIG_NAME).write_text(text, encoding="utf-8")
    return Config.load(tmp_path)


def test_default_file_matches_the_defaults(tmp_path):
    assert load(tmp_path, DEFAULT_CONFIG) == Config()


def test_missing_keys_use_the_defaults(tmp_path):
    assert load(tmp_path, 'notes_dir = "mis notas/"').notes_dir == "mis notas"


@pytest.mark.parametrize(
    "text",
    ["notes_dir =", "title = 3", 'branch = ""']
    + [f'notes_dir = "{folder}"' for folder in ("/tmp", "../out", ".")],
)
def test_invalid_files(tmp_path, text):
    with pytest.raises(DevenotError, match=CONFIG_NAME):
        load(tmp_path, text)


def test_missing_file(tmp_path):
    with pytest.raises(DevenotError, match="devenot init"):
        Config.load(tmp_path)
