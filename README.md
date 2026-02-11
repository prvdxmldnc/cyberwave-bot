# Cyberwave MVP / v0.2

## Local run
```bash
cp .env.example .env
docker compose -p cyberwave up -d --build
make migrate
```

## Server deploy
```bash
chmod +x deploy.sh scripts/rollback.sh
./deploy.sh
docker compose -p cyberwave logs -f
```

## Migrations smoke-test
```bash
docker compose -p cyberwave up -d db web
make migrate
docker compose -p cyberwave exec -T db psql -U ${POSTGRES_USER:-postgres} -d ${POSTGRES_DB:-cyberwave} -c '\dt'
```

## Two-user Telegram manual test (A=author, B=subscriber)
```bash
# 1) A: /start -> меню, создать категорию, отправить пост
# 2) B: /start u_<profile_token> -> подписаться -> получить пост
# 3) B: нажать 👍/❤️/🔥 и ↩️ Ответить
# 4) A: 🗂 Мои посты -> Открыть (видны агрегаты), 💬 Входящие (видны ответы)
# 5) Проверить: из любого "введите номер" нажатие кнопок меню выводит в нужный экран
```

## Commands
```bash
make up
make ps
make logs
make migrate
make smoke-migrate
```
