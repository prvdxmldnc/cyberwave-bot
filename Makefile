PROJECT=cyberwave

.PHONY: up down logs migrate deploy ps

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
