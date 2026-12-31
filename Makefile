.PHONY: help install dev dev-backend dev-frontend lint test build up down update

help:
	@echo "Tempo — targets:"
	@echo "  install        install backend (uv) and frontend (npm) deps"
	@echo "  dev-backend    run FastAPI with reload on :8000"
	@echo "  dev-frontend   run Vite dev server on :5173 (proxies /api)"
	@echo "  lint           ruff + mypy + eslint + tsc"
	@echo "  test           pytest + vitest"
	@echo "  build          build frontend and copy into backend/static"
	@echo "  up / down      docker compose up / down"
	@echo "  update         git pull, rebuild, restart"

install:
	cd backend && uv sync --extra dev
	cd frontend && npm install

dev-backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

dev-frontend:
	cd frontend && npm run dev

lint:
	cd backend && uv run ruff check . && uv run mypy app
	cd frontend && npm run lint && npm run typecheck

test:
	cd backend && uv run pytest -q
	cd frontend && npm run test

build:
	cd frontend && npm run build
	rm -rf backend/static && cp -r frontend/dist backend/static

up:
	docker compose up -d --build

down:
	docker compose down

update:
	git pull && docker compose up -d --build
