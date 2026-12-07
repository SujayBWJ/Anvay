.PHONY: dev test lint seed migrate purge

dev:
	@echo "Frontend: cd frontend && npm run dev"
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

test:
	cd backend && python -m pytest app report_engine -q

lint:
	ruff check backend/app backend/report_engine

seed: migrate
	cd backend && python -m app.seed

migrate:
	cd backend && alembic -c app/alembic.ini upgrade head

purge:
	cd backend && python -m app.services.retention
