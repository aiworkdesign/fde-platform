.PHONY: help test-all test-platform test-case-a test-template check-purity

PYTHON ?= python3
PYTEST ?= pytest

help:
	@echo "AI WorkDesign FDE Platform (Community Edition) Commands:"
	@echo "  make test-platform   Run fde-platform kernel, CLI & docs tests"
	@echo "  make test-case-a     Run Case A (ai-cs) reference & 4D demo suite (LLM_MODE=mock)"
	@echo "  make test-template   Run project-template runtime-lite smoke tests"
	@echo "  make test-all        Run platform + Case A + runtime-lite template tests"
	@echo "  make check-purity    Verify strict purity on platform kernel, core skills & blueprints"

test-platform:
	$(PYTEST) fde-platform/tests/ -v

test-case-a:
	cd reference && LLM_MODE=mock $(PYTEST) tests/ -v

test-template:
	cd project-template && $(PYTEST) runtime-lite/tests/ -v

test-all: test-platform test-case-a test-template

check-purity:
	$(PYTHON) fde-platform/cli/fde_cli.py check-purity --target fde-platform/kernel --strict
	$(PYTHON) fde-platform/cli/fde_cli.py check-purity --target fde-platform/skills/core --strict
	$(PYTHON) fde-platform/cli/fde_cli.py check-purity --target fde-platform/blueprints/examples --strict
