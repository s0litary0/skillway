from unittest.mock import MagicMock, patch

from django.test import override_settings
from rest_framework.test import APITestCase

from apps.auths.models import User

PASSWORD = "Demo!Skillway9284"


@override_settings(RATELIMIT_ENABLE=False)
class AuthApiTests(APITestCase):

    def setUp(self) -> None:
        self.user = User.objects.create_user("demo-a@example.com", PASSWORD)

    def login(self, email: str = "demo-a@example.com") -> dict[str, str]:
        response = self.client.post(
            "/api/auths/v1/users/login",
            {"email": email, "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        return {
            "access": response["X-Access-Token"],
            "refresh": response["X-Refresh-Token"],
        }

    def test_register_hashes_password(self) -> None:
        response = self.client.post(
            "/api/auths/v1/users/register",
            {"email": "New@Example.com", "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email="new@example.com")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_register_duplicate_email(self) -> None:
        response = self.client.post(
            "/api/auths/v1/users/register",
            {"email": "DEMO-A@example.com", "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 400)

    def test_logout_blacklists_refresh(self) -> None:
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        response = self.client.post(
            "/api/auths/v1/users/logout", {"refresh": tokens["refresh"]}
        )
        self.assertEqual(response.status_code, 205)

        response = self.client.post(
            "/api/auths/v1/token/refresh", {"refresh": tokens["refresh"]}
        )
        self.assertEqual(response.status_code, 401)

    def test_change_password(self) -> None:
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        response = self.client.post(
            "/api/auths/v1/users/change-password",
            {"old_password": PASSWORD, "new_password": "Another!Pass4821"},
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Another!Pass4821"))

    def test_list_is_staff_only(self) -> None:
        tokens = self.login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(self.client.get("/api/auths/v1/users").status_code, 403)

        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        response = self.client.get("/api/auths/v1/users?role=student")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertIn("courses_count", response.data["results"][0])

    @patch("apps.auths.views.send_password_reset_code.delay")
    def test_password_reset_with_otp(self, delay: MagicMock) -> None:
        response = self.client.post(
            "/api/auths/v1/users/password-reset", {"email": "demo-a@example.com"}
        )
        self.assertEqual(response.status_code, 200)
        code: str = delay.call_args.args[1]

        response = self.client.post(
            "/api/auths/v1/users/password-reset/confirm",
            {"email": "demo-a@example.com", "code": "000000" if code != "000000"
             else "111111", "new_password": "Reset!Pass7395"},
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.post(
            "/api/auths/v1/users/password-reset/confirm",
            {"email": "demo-a@example.com", "code": code,
             "new_password": "Reset!Pass7395"},
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Reset!Pass7395"))