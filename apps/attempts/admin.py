from django.contrib import admin

from apps.abstracts.admin import DeletedFilter, SoftDeleteAdminMixin
from apps.attempts.models import TestQuestionAttempt, TestQuestionAttemptAnswer

@admin.register(TestQuestionAttempt)
class TestQuestionAttemptAdmin(SoftDeleteAdminMixin):
    list_display = [
        "id",
        "user",
        "test_question_block",
        "status",
        "created_at",
        "deleted_at",
    ]
    list_display_links = ("id", "user")
    list_filter = (
        "status",
        "created_at",
        DeletedFilter,
    )
    search_fields = (
        "user__email",
        "test_question_block__name",
    )
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_select_related = (
        "user",
        "test_question_block",
    )
    list_per_page = 25
    readonly_fields = (
        "created_at",
    )

    fieldsets = (
        (
            "Attempt information",
            {
                "fields" : (
                    "user",
                    "test_question_block",
                    "status",
                ),
            },
        ),
        (
            "Timestamps",
            {
                "fields": (
                    "created_at",
                    "deleted_at",
                ),
            },
        ),
    )

@admin.register(TestQuestionAttemptAnswer)
class TestQuestionAttemptAnswerAdmin(SoftDeleteAdminMixin):
    list_display = (
        "id",
        "test_question_attempt",
        "test_question",
        "selected_options",
        "is_correct",
        "created_at",
        "deleted_at",
    )
    list_display_links = ("id", "test_question")
    list_filter = (
        "is_correct",
        "created_at",
        DeletedFilter,
    )
    search_fields = ("test_question_attempt__user__email", "test_question__question")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_select_related = (
        "test_question_attempt",
        "test_question",
        "test_question_attempt__user",
    )
    list_per_page = 25
    readonly_fields = (
        "created_at",
    )

    fieldsets = (
        (
            "Answer information",
            {
                "fields": (
                    "test_question_attempt",
                    "test_question",
                    "selected_options",
                    "is_correct",
                ),
            },
        ),
        (
            "Timestamps",
            {
                "fields": (
                    "created_at",
                    "deleted_at",
                ),
            },
        ),
    )