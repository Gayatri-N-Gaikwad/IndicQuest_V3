# IndicQuest V3

IndicQuest V3 is a pipeline for building a multilingual factual-knowledge benchmark for Large Language Models (LLMs) across Indian languages (**Hindi, Marathi, Bengali, Punjabi, and Gujarati**).

## Pipeline Overview

```mermaid
flowchart LR
    S["Sources (PDF & Web)<br/>config/sources.yaml"] --> E["1. Extraction<br/>01_extract.py"]
    E -->|"data/chunks/*.jsonl<br/>(Chunk)"| G["2. QA Generation (Ollama / Gemma)<br/>02_generate_qa.py"]
    G -->|"data/qa/*.jsonl<br/>(QAItem)"| V["3. Validation<br/>03_validate.py"]
    V -->|"data/validated/*.jsonl<br/>(QAItem)"| T["4. Translation (Gemini API)<br/>04_translate.py"]
    T -->|"data/translated/*.jsonl<br/>(TranslatedItem)"| OUT["Multilingual Benchmark"]
```

### Phase 1 Stages
1. **Extraction**: Fetches PDFs (`pymupdf`) and government web pages (`trafilatura`), normalizes text, and chunks content into ~200–400 word overlapping paragraphs.
2. **QA Generation**: Prompts a local Gemma model via Ollama to generate extractive English QA pairs (1–3 word answer, supporting quote, difficulty, question type, answer type). Domain is inherited from `config/sources.yaml`.
3. **Validation**: Runs deterministic checks (valid JSON, answer appears in supporting quote, answer length 1–3 words, duplicate removal).
4. **Translation**: Translates validated English questions and answers into `hi`, `mr`, `bn`, `pa`, and `gu` using the Gemini API with rate limiting, batching, and exponential backoff.

---

## Setup Instructions

### 1. Create a Virtual Environment & Install
```bash
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows (PowerShell):
.venv\Scripts\Activate.ps1

pip install -e ".[dev]"
pre-commit install
```

### 2. Configure Local Ollama
Install [Ollama](https://ollama.com/), start the server, and pull your Gemma model:
```bash
ollama pull gemma3:12b
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
```
Variables:
- `GEMINI_API_KEY`: Your Google Gemini API key (used in Stage 4).
- `OLLAMA_HOST`: Local Ollama endpoint (default `http://localhost:11434`).
- `OLLAMA_MODEL`: Optional per-machine override for the Ollama model defined in `config/pipeline.yaml`.

---

## Running Each Stage

All stages are resumable (`--resume`) and support `--limit N` for small test runs. You can run targets via `make` (Linux/macOS), `python tasks.py` (cross-platform, including Windows), or plain `python` commands:

| Stage / Task | Make Target | Cross-Platform Runner | Plain Python Command |
| :--- | :--- | :--- | :--- |
| Install dev deps | `make install` | `python tasks.py install` | `python -m pip install -e ".[dev]"` |
| Lint & type-check | `make lint` | `python tasks.py lint` | `ruff check . && mypy indicquest scripts` |
| Format code | `make format` | `python tasks.py format` | `ruff format .` |
| Run tests | `make test` | `python tasks.py test` | `python -m pytest` |
| 1. Extract | `make extract` | `python tasks.py extract` | `python scripts/01_extract.py --config config/pipeline.yaml --resume` |
| 2. Generate QA | `make generate` | `python tasks.py generate` | `python scripts/02_generate_qa.py --config config/pipeline.yaml --resume` |
| 3. Validate | `make validate` | `python tasks.py validate` | `python scripts/03_validate.py --config config/pipeline.yaml --resume` |
| 4. Translate | `make translate` | `python tasks.py translate` | `python scripts/04_translate.py --config config/pipeline.yaml --resume` |

To run the full pipeline sequentially:
```bash
python scripts/run_pipeline.py --config config/pipeline.yaml --resume
```

---

## Folder Guide

| Path | Purpose |
| :--- | :--- |
| `config/` | YAML configurations (`sources.yaml`, `pipeline.yaml`) and text prompts (`prompts/`) |
| `data/` | Gitignored intermediate and final JSONL datasets (`raw/`, `chunks/`, `qa/`, `validated/`, `translated/`) |
| `indicquest/` | Core Python package (`schemas.py`, `config.py`, `io_utils.py`, stage subpackages) |
| `scripts/` | CLI entry points for each pipeline stage and full orchestration |
| `notebooks/` | Ad-hoc exploration notebooks (never imported by `indicquest`) |
| `tests/` | Unit tests mirroring every module in `indicquest/` |
| `tasks.py` | Cross-platform Python task runner for Windows and POSIX environments |
