.PHONY: install build smoke test browser demo serve verify
install:
	uv sync --frozen
	npm ci --prefix web
build:
	npm run build --prefix web
test:
	uv run --frozen python -m pytest -q
smoke:
	uv run --frozen python -m bench.cli run --out results/dev-$$(date +%s)
browser: build
	uv run --frozen bash tests/journey.sh
demo:
	uv run --frozen python -m app.admin migrate
	ALLOW_DEMO=yes uv run --frozen python -m app.admin seed
serve:
	COOKIE_SECURE=no uv run --frozen python -m uvicorn app.api:app --host 127.0.0.1 --port 3100 --no-access-log
verify: test smoke browser

.PHONY: start review lint
start:
	uv run --frozen python demo.py
review:
	npm run review --prefix web
lint:
	uv run --frozen ruff check app bench tests verifier scripts demo.py
	npm run format:check --prefix web


.PHONY: audit
audit: review
	uv run --frozen python scripts/check_guide.py
	uv run --frozen python scripts/verify_results.py
