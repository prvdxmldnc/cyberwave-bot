# Cyberwave Bot (Telegram only)

## Run
```bash
cp .env.example .env
docker compose -p cyberwave up -d --build
make migrate
```

## Deploy (Ubuntu, Docker Compose)
```bash
chmod +x deploy.sh scripts/rollback.sh
./deploy.sh
docker compose -p cyberwave logs -f
```

## Smoke migrations
```bash
docker compose -p cyberwave up -d db bot
make migrate
docker compose -p cyberwave exec -T db psql -U ${POSTGRES_USER:-postgres} -d ${POSTGRES_DB:-cyberwave} -c '\dt'
```

## Manual check (2 Telegram accounts)
```text
A(author): /start -> создать категории (subscribers/private/link) -> ✍️ Написать
B(subscriber): открыть u_<profile_token> -> выбрать категории -> подтвердить
B: запросить приватный доступ (🔒), автор в 💬 Входящие -> 🔐 Запросы доступа -> ✅ Выдать доступ
B: открыть c_<category_token> (link) -> категория подключена
B: получает посты, жмёт 👍/❤️/🔥 и ↩️ Ответить
A: 🗂 Мои посты (пагинация), открыть пост, проверить агрегат реакций
A: 💬 Входящие -> ответы и запросы доступа
Из любого экрана кнопка 🏠 Меню и кнопки главного меню сбрасывают state
```
