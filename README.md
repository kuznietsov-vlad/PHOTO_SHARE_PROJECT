# PhotoShare

REST API для обміну фото: завантаження, теги, трансформації з QR-кодом, коментарі, рейтинги і пошук. Детальні правила описані в [docs/SPEC.md](docs/SPEC.md).

Стек: FastAPI, SQLAlchemy 2, PostgreSQL, Alembic, Cloudinary, JWT.

## Запуск у Docker

```bash
cp .env.example .env
docker compose up --build
```

У `.env` треба вписати свій `SECRET_KEY` і ключі Cloudinary. Ключ можна згенерувати так:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Документація API: http://localhost:8000/docs

## Запуск без Docker

Потрібен Python 3.13. База піднімається в контейнері, API запускається локально.

```bash
docker compose up -d db
pip install -r requirements.txt
alembic upgrade head
uvicorn src.main:app --reload
```

## Деплой

Як підняти проєкт на сервері з HTTPS, описано в [docs/DEPLOY.md](docs/DEPLOY.md).

## Перші кроки

1. Зареєструватися через `POST /api/auth/signup`. Перший користувач стає admin.
2. У `/docs` натиснути Authorize і ввести username та пароль.
3. Завантажити фото через `POST /api/photos`.

## Тести

```bash
pytest
```

База для них не потрібна, використовується SQLite в пам'яті, а Cloudinary замінений заглушкою. Щоб прогнати тести на PostgreSQL, треба вказати окрему порожню базу. Усі таблиці в ній видаляються перед кожним тестом:

```bash
TEST_DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5488/photoshare_test pytest
```

## Структура

```
src/
  routes/      маршрути і перевірка прав
  repository/  запити до бази
  schemas/     перевірка вхідних даних і формат відповідей
  services/    JWT, ролі, Cloudinary, QR-коди
  database/    моделі і підключення
alembic/       міграції
tests/
```
