import pytest

from assistant.prompts import PROMPTS_DIR, load_prompt


def test_an_empty_file_is_the_baseline():
    assert load_prompt("v0") == ""


def test_an_unknown_version_names_the_available_ones():
    with pytest.raises(FileNotFoundError, match="v0"):
        load_prompt("v99")


def test_the_text_is_trimmed(tmp_path, monkeypatch):
    (tmp_path / "vx.txt").write_text("\nYou manage tasks.\n\n", encoding="utf-8")
    monkeypatch.setattr("assistant.prompts.PROMPTS_DIR", tmp_path)
    assert load_prompt("vx") == "You manage tasks."
    assert PROMPTS_DIR.name == "prompts"
