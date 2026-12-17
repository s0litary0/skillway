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
5. Fill the database with test data (the `seed` command is `fill_all`). It needs Faker, so install the dev requirements first:
   ```
   pip install -r requirements/dev.txt
   python manage.py fill_all
   ```
   It creates teachers, students, courses, enrollments, reviews, and then lessons with blocks and tests. Test users have the password `Pass12345!` and emails like `teacher1@example.com`, `student1@example.com`. The command is safe to run again: existing data is skipped.

   Options:
   ```
   python manage.py fill_all --teachers 5 --students 20 --courses 30 --seed 7
   python manage.py fill_all --lessons-per-course 8 --questions-per-test 5 --answers-per-question 4
   python manage.py fill_all --clear
   ```
   `--clear` deletes the test data of both commands and exits. Defaults: 3 teachers, 12 students, 12 courses, seed 42.

6. In separate terminals run Celery (on Windows `--pool=solo` is required):
   ```
   celery -A settings worker -l info --pool=solo
   celery -A settings beat -l info
   ```
7. Translations: API answers in the language of the `Accept-Language` header (`en`, `ru`, `kk`). After editing `locale/*/LC_MESSAGES/django.po` run `pybabel compile -D django -d locale` and restart the server.
