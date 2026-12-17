from random import choice
from typing import Any

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandParser
from django.db import transaction

from apps.auths.models import User

FIRST_NAMES = (
    "Aruzhan", "Nursultan", "Dana", "Alikhan", "Aigerim",
    "Timur", "Madina", "Yerlan", "Kamila", "Daniyar",
)
LAST_NAMES = (
    "Abenova", "Seitkali", "Nurlanova", "Bekov", "Zhaksylyk",
    "Omarov", "Kassymova", "Tulegenov", "Akhmetova", "Sadykov",
)


class Command(BaseCommand):
    help = "Create demo users: one admin, teachers and students."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--teachers", type=int, default=5)
        parser.add_argument("--students", type=int, default=30)
        parser.add_argument("--password", type=str, default="Skillway!2026")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> str | None:
        password: str = options["password"]
        hashed_password = make_password(password)
        existing = set(User.objects.values_list("email", flat=True))

        plan = (
            ("teacher", User.Role.TEACHER, options["teachers"]),
            ("student", User.Role.STUDENT, options["students"]),
        )
        users: list[User] = []
        for prefix, role, count in plan:
            for number in range(1, count + 1):
                email = f"{prefix}{number}@skillway.kz"
                if email in existing:
                    continue
                users.append(
                    User(
                        email=email,
                        first_name=choice(FIRST_NAMES),
                        last_name=choice(LAST_NAMES),
                        role=role,
                        bio=f"Demo {prefix} #{number}",
                        password=hashed_password,
                    )
                )
        User.objects.bulk_create(users, batch_size=500)

        if "admin@skillway.kz" not in existing:
            User.objects.create_superuser("admin@skillway.kz", password)

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {len(users)} users. Password for all: {password}"
            )
        )
