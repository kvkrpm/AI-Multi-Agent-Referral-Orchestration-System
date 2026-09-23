.PHONY: dev test deploy worker poetry-install poetry-test

dev:
	uvicorn api.main:app --reload --port 8000

worker:
	rq worker pipeline scrape --url $${REDIS_URL:-redis://localhost:6379/0}

test:
	pytest -q

poetry-install:
	poetry install

poetry-test:
	poetry run pytest -q

deploy:
	@echo "Deploy via Railway: railway up"
