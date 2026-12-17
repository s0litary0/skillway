from unittest.mock import patch
 
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import caches
from django.test import override_settings
from rest_framework.test import APITestCase
 
from apps.attempts.models import TestQuestionAttempt
from apps.attempts.tasks import close_stale_attempts, send_attempt_result_email
from apps.courses.models import Course
from apps.lessons.models import Lesson, LessonBlock, TestQuestion, TestQuestionAnswer
 
LOCMEM = "django.core.cache.backends.locmem.LocMemCache"
URL = "/api/attempts/v1/"
 
 
@override_settings(CACHES={
    "default": {"BACKEND": LOCMEM, "LOCATION": "d"},
    "auth_ratelimit": {"BACKEND": LOCMEM, "LOCATION": "r"},
})
class AttemptTests(APITestCase):
    def setUp(self):
        caches["default"].clear()
        caches["auth_ratelimit"].clear()
        users = get_user_model().objects
        self.user = users.create_user("a@test.kz", "pass12345!")
        self.other = users.create_user("b@test.kz", "pass12345!")
        course = Course.objects.create(name="C", description="D", author=self.other)
        lesson = Lesson.objects.create(name="L", course=course, order=1)
        self.block = LessonBlock.objects.create(
            name="B", lesson=lesson, order=1, type="test_questions")
        self.question = TestQuestion.objects.create(question="Q", block=self.block)
        self.right = TestQuestionAnswer.objects.create(
            text="yes", is_correct=True, test_question=self.question)
        self.attempt = TestQuestionAttempt.objects.create(
            user=self.user, test_question_block=self.block)
        self.client.force_authenticate(self.user)
 
    def answer(self):
        return self.client.post(URL + "answers", {
            "test_question_attempt": self.attempt.pk,
            "test_question": self.question.pk,
            "selected_options": self.right.pk,
        })
 
    def test_attempt_crud(self):
        created = self.client.post(URL + "attempts",
                                   {"test_question_block": self.block.pk})
        self.assertEqual(created.status_code, 201)
        url = f"{URL}attempts/{created.data['id']}"
        self.assertEqual(self.client.get(URL + "attempts").status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 200)
        with patch("apps.attempts.tasks.send_attempt_result_email.delay"):
            patched = self.client.patch(url, {"status": "completed"})
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 204)
 
    def test_foreign_attempt_forbidden(self):
        self.client.force_authenticate(self.other)
        response = self.client.get(f"{URL}attempts/{self.attempt.pk}")
        self.assertEqual(response.status_code, 403)
 
    def test_submit_and_result(self):
        first = self.answer()
        self.assertEqual(first.status_code, 201)
        self.assertIsNone(first.data["is_correct"])
        self.assertEqual(self.answer().status_code, 400)
        url = f"{URL}attempts/{self.attempt.pk}"
        with patch("apps.attempts.tasks.send_attempt_result_email.delay") as delay:
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(url + "/finish")
        delay.assert_called_once()
        self.assertEqual(self.client.get(url + "/result").data["percentage"], 100.0)
 
    def test_throttling(self):
        codes = [self.client.post(URL + "attempts", {
            "test_question_block": self.block.pk}).status_code for _ in range(11)]
        self.assertEqual(codes[-1], 429)
 
    def test_tasks(self):
        # Email task must receive a completed attempt.
        TestQuestionAttempt.objects.filter(
            pk=self.attempt.pk
        ).update(
            status=TestQuestionAttempt.Status.COMPLETED
        )

        send_attempt_result_email(self.attempt.pk)

        self.assertEqual(len(mail.outbox), 1)

        # Create a separate in-progress attempt for stale closing.
        stale_attempt = TestQuestionAttempt.objects.create(
            user=self.user,
            test_question_block=self.block,
        )

        from datetime import timedelta
        from django.utils import timezone

        TestQuestionAttempt.objects.filter(
            pk=stale_attempt.pk
        ).update(
            created_at=timezone.now() - timedelta(hours=25)
        )

        result = close_stale_attempts()

        self.assertEqual(result["closed"], 1)
