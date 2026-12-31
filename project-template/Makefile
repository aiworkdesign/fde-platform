.PHONY: help verify-evidence test-lite dev-lite

FDE_CLI ?= ../fde-platform/cli/fde_cli.py

help:
	@echo "FDE Community Lite Project Template Commands:"
	@echo "  make verify-evidence   Run deterministic evidence verification into deliverables/evidence/"
	@echo "  make test-lite         Run Lite runtime smoke tests"
	@echo "  make dev-lite          Run Lite interactive CLI demo"

verify-evidence:
	python3 $(FDE_CLI) verify-evidence \
		--data-dir ./data/business \
		--knowledge-dir ./data/knowledge \
		--intake ./requirements_intake.example.json \
		--out-dir ./deliverables/evidence

test-lite:
	python3 -m pytest runtime-lite/tests -v

dev-lite:
	python3 runtime-lite/app.py
