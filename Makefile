PYTHON ?= python3

.PHONY: build merge-distilled validate test

build:
	PYTHONPATH=src $(PYTHON) -m guardrail_dataset.cli build

merge-distilled:
	PYTHONPATH=src $(PYTHON) -m guardrail_dataset.cli merge-distilled

validate:
	PYTHONPATH=src $(PYTHON) -m guardrail_dataset.cli validate

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -p "test_*.py" -v
