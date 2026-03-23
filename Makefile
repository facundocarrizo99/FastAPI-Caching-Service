.PHONY: help install dev run test lint format docker clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Install production dependencies
	pip install -e .

dev: ## Install all dependencies (including dev tools)
	pip install -e ".[dev]"

run: ## Start the development server with hot reload
	uvicorn app.main:app --reload

test: ## Run the full test suite
	pytest -v

lint: ## Run linter checks
	ruff check .

format: ## Auto-format code
	ruff format .
	ruff check --fix .

docker: ## Build and run with Docker Compose
	docker compose up --build

clean: ## Remove build artifacts and caches
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name *.egg-info -exec rm -rf {} + 2>/dev/null || true
	rm -f *.db
