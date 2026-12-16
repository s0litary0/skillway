# Skillway Django Backend Project

**Project idea:** Educationl platform for students from students, where they can share their expirience through creation of the courses with lessons and other additional educational materials.



## Local setup

1. Create and activate a virtual environment, then install dependencies:
   ```
   pip install -r requirements/base.txt
   ```
2. Create `.env` with `SKILLWAY_SECRET_KEY`, `SKILLWAY_ENV_ID=local` (see `settings/conf.py`). `SKILLWAY_REDIS_URL` is optional, the default is `redis://localhost:6379/0`.
3. Start Redis (cache, throttling, Celery broker):
   ```
   docker compose up -d
   ```
4. Apply migrations and run the server:
   ```
   python manage.py migrate
   python manage.py runserver
   ```
5. In separate terminals run Celery (on Windows `--pool=solo` is required):
   ```
   celery -A settings worker -l info --pool=solo
   celery -A settings beat -l info
   ```
6. Translations: API answers in the language of the `Accept-Language` header (`en`, `ru`, `kk`). After editing `locale/*/LC_MESSAGES/django.po` run `pybabel compile -D django -d locale` and restart the server.