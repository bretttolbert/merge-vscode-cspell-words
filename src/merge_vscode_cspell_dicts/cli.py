#!/usr/bin/env python3
import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable, Sequence, cast


def strip_jsonc(text: str) -> str:
    """Remove // comments, /* */ block comments, and trailing commas."""
    pattern = r'("(?:\\.|[^"\\])*")|//[^\r\n]*|/\*[\s\S]*?\*/'
    cleaned = re.sub(pattern, lambda m: m.group(1) or "", text)
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
    return cleaned


def read_cspell_words(
    settings_path: Path, settings_keys: Iterable[str], encoding: str
) -> set[str]:
    raw_text = settings_path.read_text(encoding=encoding)
    parsed: object = json.loads(strip_jsonc(raw_text))
    if not isinstance(parsed, dict):
        raise ValueError("top-level JSON value is not an object")
    data = cast(dict[str, object], parsed)
    words: set[str] = set()
    for key in settings_keys:
        entries = data.get(key)
        if isinstance(entries, list):
            for entry in cast(list[object], entries):
                if isinstance(entry, str):
                    words.add(entry)
    return words


def collect_cspell_words(
    root_dir: Path,
    settings_keys: Iterable[str] = ("cSpell.words", "cSpell.userWords"),
    settings_pattern: str = ".vscode/settings.json",
    encoding: str = "utf-8",
) -> list[str]:
    words: set[str] = set()
    keys = tuple(settings_keys)

    for settings_path in root_dir.rglob(settings_pattern):
        try:
            words.update(read_cspell_words(settings_path, keys, encoding))
        except (OSError, UnicodeDecodeError, ValueError) as err:
            print(f"Skipping {settings_path}: {err}")
            continue

    return sorted(words, key=str.casefold)


def update_settings_in_place(
    root_dir: Path,
    settings_pattern: str,
    settings_keys: Iterable[str],
    words: Iterable[str],
    encoding: str,
    indent: int,
) -> int:
    updated_count = 0

    for settings_path in root_dir.rglob(settings_pattern):
        try:
            raw_text = settings_path.read_text(encoding=encoding)
            parsed = json.loads(strip_jsonc(raw_text))
            if not isinstance(parsed, dict):
                print(
                    f"Skipping {settings_path}: top-level JSON value is not an object"
                )
                continue
            data = cast(dict[str, object], parsed)

            keys = list(settings_keys)
            existing_keys = [key for key in keys if key in data]
            if existing_keys:
                for settings_key in existing_keys:
                    data[settings_key] = list(words)
            else:
                data[keys[0]] = list(words)
            settings_path.write_text(
                json.dumps(data, indent=indent, ensure_ascii=False) + "\n",
                encoding=encoding,
            )
            updated_count += 1
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as err:
            print(f"Skipping {settings_path}: {err}")

    return updated_count


def update_user_settings(
    settings_path: Path,
    settings_key: str,
    words: Iterable[str],
    encoding: str,
    indent: int,
) -> None:
    try:
        data: dict[str, object]
        if settings_path.exists():
            raw_text = settings_path.read_text(encoding=encoding)
            parsed = json.loads(strip_jsonc(raw_text))
            if not isinstance(parsed, dict):
                raise ValueError("top-level JSON value is not an object")
            data = cast(dict[str, object], parsed)
        else:
            data = {}

        existing = data.get(settings_key)
        existing_words = (
            cast(list[object], existing) if isinstance(existing, list) else []
        )

        merged_by_key: dict[str, str] = {}
        for word in [
            *(entry for entry in existing_words if isinstance(entry, str)),
            *words,
        ]:
            key = word.casefold()
            merged_by_key.setdefault(key, word)

        data[settings_key] = list(merged_by_key.values())
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(
            json.dumps(data, indent=indent, ensure_ascii=False) + "\n",
            encoding=encoding,
        )
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as err:
        raise RuntimeError(f"Could not update {settings_path}: {err}") from err


def write_new_output(path: Path, content: str, encoding: str, count: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        output = path.open("x", encoding=encoding)
    except FileExistsError:
        print(
            f"Warning: output already exists; not overwriting {path}", file=sys.stderr
        )
        return
    with output:
        output.write(content)
    print(f"\nSaved {count} unique words to {path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Merge cSpell words from project VSCode settings files."
    )
    parser.add_argument(
        "--user-settings-file",
        type=Path,
        default=Path.home() / ".config" / "Code" / "User" / "settings.json",
        help="User settings file for reading or updating (default: $HOME/.config/Code/User/settings.json)",
    )
    input_group = parser.add_argument_group("Input Options")
    input_group.add_argument(
        "--input-dir",
        dest="input_dirs",
        type=Path,
        action="append",
        default=[],
        help="Directory to search recursively for VSCode workspace settings files (repeatable)",
    )
    input_group.add_argument(
        "--input-user-settings",
        action="store_true",
        help="Read words from --user-settings-file; use --update-user-settings to update it",
    )
    input_group.add_argument(
        "--input-json-key",
        dest="input_json_keys",
        action="append",
        help="Settings key containing words (repeatable) (default: cSpell.words and cSpell.userWords)",
    )
    input_group.add_argument(
        "--settings-file-pattern",
        default=".vscode/settings.json",
        help="Workspace settings file pattern (default: .vscode/settings.json)",
    )
    output_group = parser.add_argument_group("Output Options")
    output_group.add_argument(
        "--output-txt-file",
        dest="output_txt_file",
        type=Path,
        help="Write a standalone dictionary to a new plaintext file (one word per line; existing files are not overwritten)",
    )
    output_group.add_argument(
        "--output-json-file",
        dest="output_json_file",
        type=Path,
        help="Write merged words to a new JSON file using --output-json-key (existing files are not overwritten)",
    )
    print_group = output_group.add_mutually_exclusive_group()
    print_group.add_argument(
        "--print-json",
        dest="print_format",
        action="store_const",
        const="json",
        help="Print the merged words as JSON (default)",
    )
    print_group.add_argument(
        "--print-txt",
        dest="print_format",
        action="store_const",
        const="txt",
        help="Print the merged words as plaintext, one word per line",
    )
    parser.set_defaults(print_format="json")
    output_group.add_argument(
        "--update-inputs",
        action="store_true",
        help="Replace values in the target settings key(s) in every matching settings file",
    )
    output_group.add_argument(
        "--update-user-settings",
        action="store_true",
        help="Merge words into --user-settings-file at --output-json-key",
    )
    output_group.add_argument(
        "--output-json-key",
        dest="output_json_key",
        default="cSpell.userWords",
        help="Top-level key used for JSON output and user settings updates (default: cSpell.userWords)",
    )
    output_group.add_argument(
        "--encoding",
        default="utf-8",
        help="Text encoding for settings and dictionary files (default: utf-8)",
    )
    output_group.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Spaces used for formatted JSON output (default: 2)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    input_dirs = list(dict.fromkeys(args.input_dirs))
    settings_keys = args.input_json_keys or ["cSpell.words", "cSpell.userWords"]
    all_words: set[str] = set()
    for input_dir in input_dirs:
        all_words.update(
            collect_cspell_words(
                input_dir,
                settings_keys=settings_keys,
                settings_pattern=args.settings_file_pattern,
                encoding=args.encoding,
            )
        )
    user_settings = args.user_settings_file
    if args.input_user_settings:
        try:
            all_words.update(
                read_cspell_words(user_settings, settings_keys, args.encoding)
            )
        except (OSError, UnicodeDecodeError, ValueError) as err:
            print(f"Could not read {user_settings}: {err}", file=sys.stderr)
            return 1
    combined_words = sorted(all_words, key=str.casefold)

    if args.update_inputs:
        if args.input_json_keys:
            in_place_keys = list(args.input_json_keys)
            if (
                args.output_json_key != "cSpell.userWords"
                and args.output_json_key not in in_place_keys
            ):
                in_place_keys.append(args.output_json_key)
        elif args.output_json_key != "cSpell.userWords":
            in_place_keys = [args.output_json_key]
        else:
            in_place_keys = ["cSpell.userWords", "cSpell.words"]

        updated_count = 0
        updated_paths: set[Path] = set()
        for input_dir in input_dirs:
            for settings_path in input_dir.rglob(args.settings_file_pattern):
                if (
                    args.input_user_settings
                    and settings_path.resolve() == user_settings.resolve()
                ):
                    continue
                if settings_path not in updated_paths:
                    updated_paths.add(settings_path)
        if updated_paths:
            for settings_path in sorted(updated_paths):
                try:
                    raw_text = settings_path.read_text(encoding=args.encoding)
                    parsed = json.loads(strip_jsonc(raw_text))
                    if not isinstance(parsed, dict):
                        print(
                            f"Skipping {settings_path}: top-level JSON value is not an object"
                        )
                        continue
                    data = cast(dict[str, object], parsed)
                    existing_keys = [key for key in in_place_keys if key in data]
                    if existing_keys:
                        for settings_key in existing_keys:
                            data[settings_key] = list(combined_words)
                    else:
                        data[in_place_keys[0]] = list(combined_words)
                    settings_path.write_text(
                        json.dumps(data, indent=args.indent, ensure_ascii=False) + "\n",
                        encoding=args.encoding,
                    )
                    updated_count += 1
                except (OSError, UnicodeDecodeError, json.JSONDecodeError) as err:
                    print(f"Skipping {settings_path}: {err}")
        print(
            f"Updated {updated_count} settings file(s) with key(s): "
            + ", ".join(in_place_keys)
        )

    if args.update_user_settings:
        try:
            update_user_settings(
                user_settings,
                settings_key=args.output_json_key,
                words=combined_words,
                encoding=args.encoding,
                indent=args.indent,
            )
            print(f"Updated {user_settings} {args.output_json_key}")
        except RuntimeError as err:
            print(err)

    json_output = (
        json.dumps({args.output_json_key: combined_words}, indent=args.indent) + "\n"
    )
    if args.print_format == "json":
        print(json_output, end="")
    else:
        print("\n".join(combined_words))

    if args.output_txt_file:
        write_new_output(
            args.output_txt_file,
            "\n".join(combined_words) + "\n",
            args.encoding,
            len(combined_words),
        )

    if args.output_json_file:
        write_new_output(
            args.output_json_file,
            json_output,
            args.encoding,
            len(combined_words),
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
