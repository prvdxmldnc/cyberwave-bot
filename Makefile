PROJECT=cyberwave

.PHONY: up down logs migrate deploy ps smoke-migrate

up:
	docker compose -p $(PROJECT) up -d --build

down:
	docker compose -p $(PROJECT) down

logs:
	docker compose -p $(PROJECT) logs -f

migrate:
	docker compose -p $(PROJECT) run --rm web alembic upgrade head

deploy:
	./deploy.sh

ps:
	docker compose -p $(PROJECT) ps

smoke-migrate:
	docker compose -p $(PROJECT) up -d db web
	docker compose -p $(PROJECT) run --rm web alembic upgrade head
	docker compose -p $(PROJECT) exec -T db psql -U $${POSTGRES_USER:-postgres} -d $${POSTGRES_DB:-cyberwave} -c '\\dt'
