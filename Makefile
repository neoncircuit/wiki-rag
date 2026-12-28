# Developer entry points for wiki-rag. Primary target is WSL/bash.
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
VENV_PY := $(ROOT)/.venv/bin/python
BACKEND := $(ROOT)/apps/backend-py

.PHONY: setup ensure dev test lint model-fit

setup:
	bash "$(ROOT)/setup.sh"

ensure:
	bash "$(ROOT)/scripts/ensure-deps.sh"

dev:
	bash "$(ROOT)/scripts/dev.sh"

test:
	bash "$(ROOT)/scripts/ensure-deps.sh"
	cd "$(BACKEND)" && "$(VENV_PY)" -m pytest tests/ --tb=short -k "not integration"

lint:
	bash "$(ROOT)/scripts/ensure-deps.sh"
	cd "$(BACKEND)" && "$(ROOT)/.venv/bin/ruff" check . && "$(ROOT)/.venv/bin/ruff" format --check .
	cd "$(ROOT)" && pnpm --filter frontend-ts lint

# Optional host tool. Reports hardware suitability only, not RAG answer quality.
model-fit:
	@command -v llmfit >/dev/null 2>&1 || { echo "llmfit is not installed on PATH. See docs/configuration.md."; exit 1; }
	llmfit --max-context 8192 fit
