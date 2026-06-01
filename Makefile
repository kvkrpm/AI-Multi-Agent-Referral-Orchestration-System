.PHONY: dev test deploy worker

dev:
	uvicorn backend.api.main:app --reload --port 8000

worker:
	rq worker pipeline scrape --url $${REDIS_URL:-redis://localhost:6379/0}

test:
	pytest -q

deploy:
	@echo "Deploy via Railway: railway up"
