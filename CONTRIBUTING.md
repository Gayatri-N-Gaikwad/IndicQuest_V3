# Contributing to IndicQuest V3

Thank you for contributing to **IndicQuest V3**! Because a 4-person team works across stages in parallel, consistency and clean interfaces are critical.

## Coding Conventions

- **Type Hints & Docstrings**: All functions and methods must include full Python 3.11+ type annotations and Google-style docstrings.
- **Formatting & Linting**: Format and lint with `ruff` (`ruff format .` and `ruff check .`) and run `mypy indicquest scripts`. Pre-commit hooks must pass before every commit.
- **Function Size & Scope**: Keep functions single-responsibility and under ~40 lines.
- **Logging**: Use Python's `logging` module via `indicquest.logging_utils.get_logger`; never use `print()`.
- **Configuration & Prompts**: Put settings in `config/` and prompts in `config/prompts/*.txt` — never hardcode them inside Python modules.
- **Secrets & Data**: Never commit `.env`, API keys, raw downloads, or generated JSONL files under `data/`.
- **Schema Stability**: **Any change to `indicquest/schemas.py` requires a team heads-up** before opening/merging a PR, as every pipeline stage depends on those Pydantic models.
- **Tests**: Add or update unit tests under `tests/` for every new or modified function.

## Git Workflow

- `main` is protected. Never push directly to `main`.
- Create a branch named `feature/<short-description>` (or `fix/<short-description>`).
- Use [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `refactor:`, `test:`.
- Open a Pull Request and get **at least 1 reviewer approval** (plus green CI checks) before merging.

---

## How to Add a New Data Source

1. Open `config/sources.yaml`.
2. Append a new entry under `sources:` following the required schema:
   ```yaml
   - id: unique_source_id
     name: Human-readable Source Title
     url_or_path: https://example.gov.in/document.pdf
     type: pdf        # "pdf" or "web"
     domain: polity   # Domain inherited by all generated QAItems
     language: en     # Source document language
   ```
3. Verify the config loads cleanly by running:
   ```bash
   python scripts/01_extract.py --config config/pipeline.yaml --limit 1
   ```
4. Never commit downloaded source files to `data/raw/`.

---

## How to Modify a Prompt

1. Locate the prompt template in `config/prompts/`:
   - `config/prompts/qa_generation.txt` (Stage 2)
   - `config/prompts/translation.txt` (Stage 4)
2. Edit the template text while preserving all `{placeholder}` variable names expected by the generator/translator modules.
3. Test your prompt on a small sample using `--limit`:
   ```bash
   python scripts/02_generate_qa.py --config config/pipeline.yaml --limit 5
   ```
4. Include sample input/output notes in your PR description when changing prompt wording or JSON instructions.
