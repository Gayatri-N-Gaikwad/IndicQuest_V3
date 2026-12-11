# Copilot & AI Assistant Instructions — IndicQuest V3

Follow these project conventions on every change:

1. **Architecture & Boundaries**
   - Keep all pipeline settings (paths, model names, batch sizes, languages, rate limits) in `config/` and load them via `indicquest/config.py`. Never hardcode them.
   - Keep LLM prompts in `config/prompts/*.txt`, never embedded in Python source strings.
   - Keep secrets (`GEMINI_API_KEY`, `OLLAMA_HOST`, `OLLAMA_MODEL`) in environment variables / `.env`, never in code or YAML.
   - Never import from `notebooks/` into `indicquest/` or `scripts/`.
   - Any modification to `indicquest/schemas.py` affects every pipeline stage and requires explicit team notification before merging.

2. **Code Style & Typing**
   - Python 3.11+ with full type annotations on all functions and methods.
   - Use Google-style docstrings on every module, class, and function.
   - Keep functions focused, single-responsibility, and roughly <= 40 lines.
   - Use Python's `logging` module (via `indicquest.logging_utils`), never `print()`.
   - Stages must remain resumable: append records to JSONL incrementally and skip already-processed IDs when `--resume` is set.

3. **Quality Gates & Git Workflow**
   - Format and lint with `ruff` (`ruff format .` and `ruff check .`) and type-check with `mypy indicquest scripts`.
   - Pre-commit hooks must pass before committing.
   - Add or update unit tests in `tests/` for every new or modified function.
   - Use `feature/<name>` branches off protected `main` and conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`).
   - Never commit files inside `data/` (except `.gitkeep`) or `.env`.
