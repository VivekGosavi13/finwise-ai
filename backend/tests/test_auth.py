from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.finance.models import Category
from apps.users.models import User

from .base import make_user


class AuthTests(TestCase):
    def setUp(self):
        cache.clear()
        self.c = APIClient()

    def test_register_creates_profile_and_default_categories(self):
        r = self.c.post("/api/auth/register/", {"email": "New@Example.com", "password": "Str0ng!Passw0rd", "first_name": "N", "currency": "eur"})
        self.assertEqual(r.status_code, 201)
        u = User.objects.get(email="new@example.com")
        self.assertEqual(u.profile.currency, "EUR")
        self.assertEqual(Category.objects.filter(user=u, type="expense").count(), 12)
        self.assertEqual(Category.objects.filter(user=u, type="income").count(), 6)
        self.assertNotIn("password", r.json()["user"])

    def test_register_rejects_weak_and_duplicate(self):
        self.assertEqual(self.c.post("/api/auth/register/", {"email": "a@b.com", "password": "123"}).status_code, 400)
        make_user("dup@example.com")
        r = self.c.post("/api/auth/register/", {"email": "DUP@example.com", "password": "Str0ng!Passw0rd"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "validation_error")

    def test_passwords_are_hashed(self):
        u = make_user()
        self.assertTrue(u.password.startswith(("pbkdf2_", "argon2", "bcrypt")))

    def test_login_refresh_logout_blacklists(self):
        make_user("l@example.com")
        r = self.c.post("/api/auth/login/", {"email": "L@example.com", "password": "Str0ng!Passw0rd"})
        self.assertEqual(r.status_code, 200)
        access, refresh = r.json()["access"], r.json()["refresh"]
        self.c.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(self.c.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.c.post("/api/auth/logout/", {"refresh": refresh}).status_code, 204)
        self.c.credentials()
        self.assertEqual(self.c.post("/api/auth/refresh/", {"refresh": refresh}).status_code, 401)

    def test_bad_login(self):
        make_user("l@example.com")
        self.assertEqual(self.c.post("/api/auth/login/", {"email": "l@example.com", "password": "nope"}).status_code, 401)

    def test_protected_routes_require_auth(self):
        for url in ["/api/transactions/", "/api/accounts/", "/api/budgets/", "/api/goals/", "/api/dashboard/summary/", "/api/ai/chat/"]:
            self.assertEqual(self.c.get(url).status_code, 401, url)

    def test_password_reset_flow(self):
        u = make_user("r@example.com")
        self.assertEqual(self.c.post("/api/auth/password-reset/", {"email": "r@example.com"}).status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        # unknown email: same response, no mail
        self.assertEqual(self.c.post("/api/auth/password-reset/", {"email": "none@example.com"}).status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        uid = body.split("uid=")[1].split("&")[0]
        token = body.split("token=")[1].split()[0]
        r = self.c.post("/api/auth/password-reset/confirm/", {"uid": uid, "token": token, "new_password": "An0ther!Passw0rd"})
        self.assertEqual(r.status_code, 200)
        u.refresh_from_db()
        self.assertTrue(u.check_password("An0ther!Passw0rd"))
        # token is single use
        r = self.c.post("/api/auth/password-reset/confirm/", {"uid": uid, "token": token, "new_password": "Third!Passw0rd9"})
        self.assertEqual(r.status_code, 400)

    def test_change_password_requires_current(self):
        u = make_user()
        c = APIClient(); c.force_authenticate(u)
        self.assertEqual(c.post("/api/auth/change-password/", {"current_password": "bad", "new_password": "An0ther!Passw0rd"}).status_code, 400)
        self.assertEqual(c.post("/api/auth/change-password/", {"current_password": "Str0ng!Passw0rd", "new_password": "An0ther!Passw0rd"}).status_code, 200)

    def test_login_is_rate_limited(self):
        make_user("t@example.com")
        with override_settings(THROTTLE_RATES={"auth": "3/min", "ai": "100/min", "heavy": "100/min"}):
            cache.clear()
            codes = [self.c.post("/api/auth/login/", {"email": "t@example.com", "password": "bad"}).status_code for _ in range(5)]
        self.assertIn(429, codes)
        self.assertEqual(codes[:3], [401, 401, 401])

    def test_profile_update_and_delete_account(self):
        u = make_user()
        c = APIClient(); c.force_authenticate(u)
        r = c.patch("/api/auth/me/", {"first_name": "Zed", "currency": "gbp", "theme": "light"})
        self.assertEqual(r.json()["currency"], "GBP")
        self.assertEqual(c.delete("/api/auth/me/", {"password": "wrong"}).status_code, 400)
        self.assertEqual(c.delete("/api/auth/me/", {"password": "Str0ng!Passw0rd"}).status_code, 204)
        self.assertFalse(User.objects.filter(pk=u.pk).exists())
