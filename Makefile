PYTHON ?= python
CONFIG ?= config/pipeline.yaml

.PHONY: install lint format test extract generate validate translate

install:
	$(PYTHON) -m pip install -e ".[dev]"
	pre-commit install

lint:
	ruff check .
	mypy indicquest scripts

format:
	ruff format .
	ruff check --fix .

test:
	pytest

extract:
	$(PYTHON) scripts/01_extract.py --config $(CONFIG) --resume

generate:
	$(PYTHON) scripts/02_generate_qa.py --config $(CONFIG) --resume

validate:
	$(PYTHON) scripts/03_validate.py --config $(CONFIG) --resume

translate:
	$(PYTHON) scripts/04_translate.py --config $(CONFIG) --resume
