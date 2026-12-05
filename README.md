# Merge VS Code cSpell Words

Collect and merge cSpell word lists from VS Code workspace settings and (optionally) user settings. Words are deduplicated and sorted without regard to case. Results can be printed as JSON, written to new text or JSON files, or used to update (workspace and/or user) settings files.

## Install

Python 3.10 or newer and [uv](https://docs.astral.sh/uv/) are required.

```bash
uv venv
source .venv/bin/activate # or `direnv allow`
uv pip install -e .
```

The install provides the `merge-vscode-cspell-words` command. You can also run the package with `python -m merge_vscode_cspell_words`.

## Usage

#### Merge words from workspace settings files in one or more project directories (each input-dir is searched recursively for one or more settings files)

```bash
merge-vscode-cspell-words --input-dir ./projects-a --input-dir ./projects-b
```

#### Read from user settings and workspace settings and write merged result to a plaintext dictionary

```bash
merge-vscode-cspell-words --input-user-settings --input-dir ./projects-a --output-txt-file ./cspell-words.txt
```

Print merged words as plaintext, one word per line, instead of the default JSON:

```bash
merge-vscode-cspell-words --input-dir ./projects-a --print-txt
```

#### Merge words from the selected projects and update their settings files in place with the merged result

```bash
merge-vscode-cspell-words --input-dir ./project-a --input-dir ./project-b --update-inputs
```

#### Merge words from workspace settings into your user settings

```bash
merge-vscode-cspell-words --input-dir ./project-a --input-dir ./project-b --update-user-settings
```

Use `--help` (or `-h`) to see all input, output, and settings-update options. Existing output files are not overwritten.

## Development

Install the project and pytest into the active environment, then run the test suite:

```bash
uv pip install -e ".[dev]"
pytest
```