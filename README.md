# Cyberwave MVP

## Запуск
1. `cp .env.example .env`
2. `docker compose up --build -d db`
3. `docker compose run --rm bot alembic upgrade head`
4. `docker compose up --build bot web`

## Тесты
- `pytest`

## Server deploy
```bash
cp .env.example .env
vim .env
chmod +x deploy.sh scripts/rollback.sh
./deploy.sh
make ps
make logs
make migrate
```

## Deploy smoke test
```bash
docker compose -p cyberwave up -d db web
docker compose -p cyberwave run --rm web alembic upgrade head
docker compose -p cyberwave exec -T db psql -U ${POSTGRES_USER:-postgres} -d ${POSTGRES_DB:-cyberwave} -c '\dt'
```

## Rollback
```bash
./scripts/rollback.sh <commit-or-tag>
git checkout main
./deploy.sh
```

## .env example
```bash
cat .env.example
```

## Прогресс
- Шаг 1: каркас + модели + alembic + docker-compose.
- Шаг 2: бот `/start` + главное меню + регистрация user.
- Шаг 3: категории (CRUD) + “Доступ” + ссылки.

- Шаг 4: подписка по u_/c_ + управление подписками.
- Шаг 5: постинг + outbox deliveries + воркер рассылки.
- Шаг 6: "Подписчики" (список + изменить + блок).
- Шаг 7: сайт (просмотр постов) + auth через web_<nonce>.
- Шаг 8: pytest на ключевую бизнес-логику (получатели, доступы, ссылки).
