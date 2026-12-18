import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1] / "src" / "merge_vscode_cspell_words" / "cli.py"
)


@pytest.fixture
def home(tmp_path: Path) -> Path:
    home_path = tmp_path / "home"
    home_path.mkdir()
    return home_path


@pytest.fixture
def user_settings(home: Path) -> Path:
    settings_path = home / ".config/Code/User/settings.json"
    settings_path.parent.mkdir(parents=True)
    return settings_path


def run_script(home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        env={**os.environ, "HOME": str(home)},
        capture_output=True,
        text=True,
        check=False,
    )


def test_default_indent_is_four_spaces(home: Path, user_settings: Path) -> None:
    user_settings.write_text(
        '{"cSpell.userWords": ["zebra", "apple"]}', encoding="utf-8"
    )
    result = run_script(home, "--input-user-settings")
    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        '{\n    "cSpell.userWords": [\n        "apple",\n        "zebra"\n    ]\n}\n'
    )


def test_user_settings_alone_and_custom_key(home: Path, user_settings: Path) -> None:
    user_settings.write_text(
        '// comment\n{"cSpell.userWords": ["user"], "custom": ["other", "other"]}',
        encoding="utf-8",
    )
    result = run_script(home, "--input-user-settings")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"cSpell.userWords": ["user"]}

    result = run_script(home, "--input-user-settings", "--input-json-key", "custom")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"cSpell.userWords": ["other"]}


def test_combined_inputs_and_update_inputs_leave_user_settings_unchanged(
    home: Path, user_settings: Path, tmp_path: Path
) -> None:
    original = '// keep comment\n{"cSpell.userWords": ["user"]}\n'
    user_settings.write_text(original, encoding="utf-8")
    project = tmp_path / "projects" / "nested" / ".vscode" / "settings.json"
    project.parent.mkdir(parents=True)
    project.write_text('{"cSpell.words": ["project", "user"]}', encoding="utf-8")
    output = tmp_path / "words.txt"

    result = run_script(
        home,
        "--input-user-settings",
        "--input-dir",
        str(tmp_path / "projects"),
        "--update-inputs",
        "--output-txt-file",
        str(output),
    )
    assert result.returncode == 0, result.stderr
    assert user_settings.read_text(encoding="utf-8") == original
    assert json.loads(project.read_text())["cSpell.words"] == ["project", "user"]
    assert output.read_text() == "project\nuser\n"


def test_update_user_settings_includes_project_words(
    home: Path, user_settings: Path, tmp_path: Path
) -> None:
    user_settings.write_text('{"cSpell.userWords": ["user"]}', encoding="utf-8")
    project = tmp_path / "projects" / ".vscode" / "settings.json"
    project.parent.mkdir(parents=True)
    project.write_text('{"cSpell.words": ["project"]}', encoding="utf-8")
    result = run_script(
        home,
        "--input-user-settings",
        "--input-dir",
        str(tmp_path / "projects"),
        "--update-user-settings",
    )
    assert result.returncode == 0, result.stderr
    data = json.loads(user_settings.read_text(encoding="utf-8"))
    assert set(data["cSpell.userWords"]) == {"project", "user"}


def test_overlapping_input_directory_does_not_update_user_settings(
    home: Path, user_settings: Path
) -> None:
    original = '// keep comment\n{"cSpell.userWords": ["user"]}\n'
    user_settings.write_text(original, encoding="utf-8")
    result = run_script(
        home,
        "--input-user-settings",
        "--input-dir",
        str(home),
        "--settings-file-pattern",
        "settings.json",
        "--update-inputs",
    )
    assert result.returncode == 0, result.stderr
    assert user_settings.read_text(encoding="utf-8") == original


def test_custom_user_settings_file_for_input_and_output(
    home: Path, user_settings: Path, tmp_path: Path
) -> None:
    custom = tmp_path / "custom" / "settings.json"
    custom.parent.mkdir(parents=True)
    custom.write_text('{"cSpell.userWords": ["custom"]}', encoding="utf-8")
    user_settings.write_text('{"cSpell.userWords": ["default"]}', encoding="utf-8")
    project = tmp_path / "projects" / ".vscode" / "settings.json"
    project.parent.mkdir(parents=True)
    project.write_text('{"cSpell.words": ["project"]}', encoding="utf-8")

    result = run_script(
        home,
        "--user-settings-file",
        str(custom),
        "--input-user-settings",
        "--input-dir",
        str(tmp_path / "projects"),
        "--update-user-settings",
    )
    assert result.returncode == 0, result.stderr
    assert set(json.loads(custom.read_text(encoding="utf-8"))["cSpell.userWords"]) == {
        "custom",
        "project",
    }
    assert json.loads(user_settings.read_text(encoding="utf-8"))[
        "cSpell.userWords"
    ] == ["default"]


def test_custom_user_settings_file_for_input_only(
    home: Path, user_settings: Path, tmp_path: Path
) -> None:
    custom = tmp_path / "custom.json"
    custom.write_text('{"cSpell.userWords": ["custom"]}', encoding="utf-8")
    user_settings.write_text('{"cSpell.userWords": ["default"]}', encoding="utf-8")
    result = run_script(
        home,
        "--user-settings-file",
        str(custom),
        "--input-user-settings",
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"cSpell.userWords": ["custom"]}


def test_custom_user_settings_file_for_output_only(
    home: Path, user_settings: Path, tmp_path: Path
) -> None:
    custom = tmp_path / "custom.json"
    custom.write_text('{"cSpell.userWords": ["custom"]}', encoding="utf-8")
    original_default = '{"cSpell.userWords": ["default"]}'
    user_settings.write_text(original_default, encoding="utf-8")
    project = tmp_path / "projects" / ".vscode" / "settings.json"
    project.parent.mkdir(parents=True)
    project.write_text('{"cSpell.words": ["project"]}', encoding="utf-8")
    result = run_script(
        home,
        "--user-settings-file",
        str(custom),
        "--input-dir",
        str(tmp_path / "projects"),
        "--update-user-settings",
    )
    assert result.returncode == 0, result.stderr
    assert set(json.loads(custom.read_text(encoding="utf-8"))["cSpell.userWords"]) == {
        "custom",
        "project",
    }
    assert user_settings.read_text(encoding="utf-8") == original_default


def test_custom_user_settings_is_excluded_from_input_updates(
    home: Path, tmp_path: Path
) -> None:
    custom = tmp_path / "settings.json"
    original = '// preserve comment\n{"cSpell.userWords": ["custom"]}\n'
    custom.write_text(original, encoding="utf-8")
    result = run_script(
        home,
        "--user-settings-file",
        str(custom),
        "--input-user-settings",
        "--input-dir",
        str(tmp_path),
        "--settings-file-pattern",
        "settings.json",
        "--update-inputs",
    )
    assert result.returncode == 0, result.stderr
    assert custom.read_text(encoding="utf-8") == original


@pytest.mark.parametrize("contents", [None, "[]", "{"])
def test_missing_and_invalid_user_settings_fail(
    home: Path, user_settings: Path, contents: str | None
) -> None:
    if contents is not None:
        user_settings.write_text(contents, encoding="utf-8")
    result = run_script(home, "--input-user-settings")
    assert result.returncode != 0
    assert "Could not read" in result.stderr


def test_text_and_json_output_with_custom_key_and_indent(
    home: Path, user_settings: Path, tmp_path: Path
) -> None:
    user_settings.write_text(
        '{"cSpell.userWords": ["zebra", "apple", "apple"]}', encoding="utf-8"
    )
    text_output = tmp_path / "output" / "words.txt"
    json_output = tmp_path / "output" / "words.json"
    result = run_script(
        home,
        "--input-user-settings",
        "--output-txt-file",
        str(text_output),
        "--output-json-file",
        str(json_output),
        "--output-json-key",
        "cSpell.words",
        "--indent",
        "4",
    )
    assert result.returncode == 0, result.stderr
    assert text_output.read_text(encoding="utf-8") == "apple\nzebra\n"
    assert json_output.read_text(encoding="utf-8") == (
        '{\n    "cSpell.words": [\n        "apple",\n        "zebra"\n    ]\n}\n'
    )
    assert json.loads(result.stdout.split("\n\nSaved")[0]) == {
        "cSpell.words": ["apple", "zebra"]
    }


def test_existing_outputs_are_not_overwritten(
    home: Path, user_settings: Path, tmp_path: Path
) -> None:
    user_settings.write_text('{"cSpell.words": ["word"]}', encoding="utf-8")
    text_output = tmp_path / "words.txt"
    json_output = tmp_path / "words.json"
    text_output.write_text("existing text", encoding="utf-8")
    json_output.write_text("existing json", encoding="utf-8")
    result = run_script(
        home,
        "--input-user-settings",
        "--output-txt-file",
        str(text_output),
        "--output-json-file",
        str(json_output),
    )
    assert result.returncode == 0, result.stderr
    assert text_output.read_text(encoding="utf-8") == "existing text"
    assert json_output.read_text(encoding="utf-8") == "existing json"
    assert (
        f"Warning: output already exists; not overwriting {text_output}"
        in result.stderr
    )
    assert (
        f"Warning: output already exists; not overwriting {json_output}"
        in result.stderr
    )


@pytest.mark.parametrize("indent", [0, 4])
def test_printed_json_matches_file_exactly(
    home: Path, user_settings: Path, tmp_path: Path, indent: int
) -> None:
    user_settings.write_text(
        '{"cSpell.userWords": ["café", "alpha"]}', encoding="utf-8"
    )
    output = tmp_path / f"words-{indent}.json"
    result = run_script(
        home,
        "--input-user-settings",
        "--print-json",
        "--output-json-file",
        str(output),
        "--output-json-key",
        "custom.words",
        "--indent",
        str(indent),
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        output.read_text(encoding="utf-8") + f"\nSaved 2 unique words to {output}\n"
    )


def test_same_output_path_is_not_overwritten(home: Path, tmp_path: Path) -> None:
    output = tmp_path / "same"
    result = run_script(
        home, "--output-txt-file", str(output), "--output-json-file", str(output)
    )
    assert result.returncode == 0, result.stderr
    assert output.read_text(encoding="utf-8") == "\n"
    assert f"not overwriting {output}" in result.stderr


def test_existing_dangling_symlink_is_not_followed(home: Path, tmp_path: Path) -> None:
    target = tmp_path / "missing"
    output = tmp_path / "words.json"
    output.symlink_to(target)
    result = run_script(home, "--output-json-file", str(output))
    assert result.returncode == 0, result.stderr
    assert output.is_symlink()
    assert not target.exists()
    assert f"not overwriting {output}" in result.stderr


def test_printed_text_is_one_word_per_line(home: Path, user_settings: Path) -> None:
    user_settings.write_text(
        '{"cSpell.userWords": ["zebra", "apple", "apple"]}', encoding="utf-8"
    )
    result = run_script(home, "--input-user-settings", "--print-txt")
    assert result.returncode == 0, result.stderr
    assert result.stdout == "apple\nzebra\n"


def test_print_formats_are_mutually_exclusive(home: Path) -> None:
    result = run_script(home, "--print-json", "--print-txt")
    assert result.returncode == 2
    assert "not allowed with argument" in result.stderr
