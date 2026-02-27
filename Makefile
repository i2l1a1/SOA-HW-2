generate:
	npm run generate

build: generate
	python3 -m pip install -r requirements.txt

migrate:
	docker compose up -d postgres && sleep 2 && docker compose run --rm flyway

run:
	python3 -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
