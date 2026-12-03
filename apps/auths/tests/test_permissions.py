from types import SimpleNamespace
from urllib import request

from django.test import SimpleTestCase

from apps.auths.permissions import (
    IsUserOwner,
    IsUserOwnerOrAdmin,
)

class IsUserOwnerTests(SimpleTestCase):

    def setUp(self):
        self.permission = IsUserOwner()
        self.view = SimpleNamespace()

        self.owner = SimpleNamespace(
            pk=1,
            is_authenticated=True,
            is_staff=False,
        )

        self.other_user = SimpleNamespace(
            pk=2,
            is_authenticated=True,
            is_staff=False,
        )

        self.anonymous_user = SimpleNamespace(
            pk=None,
            is_authenticated=False,
            is_staff=False,
        )

        self.obj = SimpleNamespace(pk=1)

    def test_owner_can_access_own_object(self):
        request = SimpleNamespace(user=self.owner)

        self.assertTrue(
            self.permission.has_object_permission(
                request,
                self.view,
                self.obj,
            )
        )

    def test_user_cannot_access_another_object(self):
        request = SimpleNamespace(user=self.other_user)

        self.assertFalse(
            self.permission.has_object_permission(
                request,
                self.view,
                self.obj,
            )
        )

class IsUserOwnerOrAdminTests(SimpleTestCase):

    def setUp(self):
        self.permission = IsUserOwnerOrAdmin()
        self.view = SimpleNamespace()

        self.owner = SimpleNamespace(
            pk=1,
            is_authenticated=True,
            is_staff=False,
        )

        self.other_user = SimpleNamespace(
            pk=2,
            is_authenticated=True,
            is_staff=False,
        )

        self.admin = SimpleNamespace(
            pk=3,
            is_authenticated=True,
            is_staff=True,
        )

        self.anonymous_user = SimpleNamespace(
            pk=None,
            is_authenticated=False,
            is_staff=False,
        )

        self.obj = SimpleNamespace(pk=1)

    def test_owner_can_access_own_object(self):
        request = SimpleNamespace(user=self.owner)

        self.assertTrue(
            self.permission.has_object_permission(
                request,
                self.view,
                self.obj,
            )
        )

    def test_admin_can_access_another_object(self):
        request = SimpleNamespace(user=self.admin)

        self.assertTrue(
            self.permission.has_object_permission(
                request,
                self.view,
                self.obj,
            )
        )

    def test_regular_user_cannot_access_another_object(self):
        request = SimpleNamespace(user=self.other_user)

        self.assertFalse(
            self.permission.has_object_permission(
                request,
                self.view,
                self.obj,
            )
        )

    def test_anonymous_user_cannot_access_object(self):
        request = SimpleNamespace(user=self.anonymous_user)

        self.assertFalse(
            self.permission.has_object_permission(
                request,
                self.view,
                self.obj,
            )
        )