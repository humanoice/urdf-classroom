export MODAL_PROFILE ?= sitthaveet

.PHONY: setup build local test deploy smoke
setup:
	uv sync --frozen
	npm ci
	$(MAKE) build
build:
	npm run build
local: build
	uv run uvicorn cloud.local:app --host 127.0.0.1 --port 8010
test: build
	uv run pytest -q
	uv run ruff check classroom cloud tests
	uv run ruff format --check classroom cloud tests
	npx prettier --check cloud/*.mjs web/*.js web/*.html web/*.css
deploy: build
	uv run modal deploy -m cloud.app
smoke:
	uv run python -m tests.smoke "$(URL)"
