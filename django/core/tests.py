from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings


class ProductionAuthenticationBoundaryTests(TestCase):
    @override_settings(DEBUG=False)
    def test_as_user_query_does_not_authenticate_in_production(self):
        response = self.client.get(
            "/play/?as_user=leo.green@student.cga.school"
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/")
        self.assertFalse(
            get_user_model().objects.filter(
                email="leo.green@student.cga.school"
            ).exists()
        )

    @override_settings(DEBUG=False)
    def test_stale_as_user_session_does_not_authenticate_in_production(self):
        session = self.client.session
        session["as_user"] = "jon@jon-trading.com"
        session.save()

        response = self.client.get("/play/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/")
        self.assertFalse(
            get_user_model().objects.filter(
                email="jon@jon-trading.com"
            ).exists()
        )

    @override_settings(DEBUG=False)
    def test_login_chooser_is_not_available_in_production(self):
        response = self.client.get("/login/")
        self.assertEqual(response.status_code, 404)


    @override_settings(DEBUG=False)
    def test_forged_cloudflare_email_header_does_not_authenticate(self):
        response = self.client.get(
            "/play/",
            HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL="jon@jon-trading.com",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/")

    @override_settings(DEBUG=False)
    def test_forged_forwarded_email_header_does_not_authenticate(self):
        response = self.client.get(
            "/play/",
            HTTP_X_FORWARDED_EMAIL="jon@jon-trading.com",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/")


class DevelopmentAuthenticationConvenienceTests(TestCase):
    @override_settings(DEBUG=True)
    def test_as_user_remains_available_in_debug_mode(self):
        response = self.client.get(
            "/play/?as_user=leo.green@student.cga.school"
        )
        self.assertEqual(response.status_code, 200)
        user = get_user_model().objects.get(
            email="leo.green@student.cga.school"
        )
        self.assertTrue(user.is_authenticated)

    @override_settings(DEBUG=True)
    def test_arbitrary_student_domain_is_not_promoted_to_superuser(self):
        response = self.client.get(
            "/play/?as_user=someone@student.cga.school"
        )
        self.assertEqual(response.status_code, 200)
        user = get_user_model().objects.get(
            email="someone@student.cga.school"
        )
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)


class CloudflareAccessJwtTests(TestCase):
    TEAM = "yellow-night-031d.cloudflareaccess.com"
    AUD = "c46ff7eb3412f19ac870a00d6dd429e9258fc3a1194f16e7c00e35978c2bd7a2"
    EMAIL = "jon@jon-trading.com"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        import jwt
        from cryptography.hazmat.primitives.asymmetric import rsa

        cls.jwt = jwt
        cls.private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        cls.public_key = cls.private_key.public_key()

        cls.other_private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )

    def _token(
        self,
        *,
        issuer=None,
        audience=None,
        email=None,
        expires_in=300,
        signing_key=None,
    ):
        import time

        now = int(time.time())
        return self.jwt.encode(
            {
                "iss": issuer or f"https://{self.TEAM}",
                "aud": audience or self.AUD,
                "email": email or self.EMAIL,
                "iat": now,
                "exp": now + expires_in,
            },
            signing_key or self.private_key,
            algorithm="RS256",
            headers={"kid": "test-key"},
        )

    def _patched_jwk_client(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        public_key = self.public_key

        class FakeJwkClient:
            def __init__(self, url):
                self.url = url

            def get_signing_key_from_jwt(self, token):
                return SimpleNamespace(key=public_key)

        return patch("core.middleware.jwt.PyJWKClient", FakeJwkClient)

    @override_settings(
        DEBUG=False,
        CLOUDFLARE_ACCESS_TEAM_DOMAIN=TEAM,
        CLOUDFLARE_ACCESS_AUD=AUD,
        LEOLAND_ADMIN_EMAIL=EMAIL,
        LEOLAND_ALLOWED_EMAILS={
            "jon@jon-trading.com",
            "leo.green@student.cga.school",
        },
    )
    def test_valid_access_assertion_authenticates_api(self):
        with self._patched_jwk_client():
            response = self.client.get(
                "/api/",
                HTTP_CF_ACCESS_JWT_ASSERTION=self._token(),
            )

        self.assertEqual(response.status_code, 200)

        user = get_user_model().objects.get(email=self.EMAIL)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)

    @override_settings(
        DEBUG=False,
        CLOUDFLARE_ACCESS_TEAM_DOMAIN=TEAM,
        CLOUDFLARE_ACCESS_AUD=AUD,
        LEOLAND_ADMIN_EMAIL=EMAIL,
        LEOLAND_ALLOWED_EMAILS={
            "jon@jon-trading.com",
            "leo.green@student.cga.school",
        },
    )
    def test_api_without_assertion_fails_closed(self):
        response = self.client.get("/api/")
        self.assertEqual(response.status_code, 401)

    @override_settings(
        DEBUG=False,
        CLOUDFLARE_ACCESS_TEAM_DOMAIN=TEAM,
        CLOUDFLARE_ACCESS_AUD=AUD,
        LEOLAND_ADMIN_EMAIL=EMAIL,
        LEOLAND_ALLOWED_EMAILS={
            "jon@jon-trading.com",
            "leo.green@student.cga.school",
        },
    )
    def test_wrong_audience_is_rejected(self):
        with self._patched_jwk_client():
            response = self.client.get(
                "/play/",
                HTTP_CF_ACCESS_JWT_ASSERTION=self._token(
                    audience="not-leoland"
                ),
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/")

    @override_settings(
        DEBUG=False,
        CLOUDFLARE_ACCESS_TEAM_DOMAIN=TEAM,
        CLOUDFLARE_ACCESS_AUD=AUD,
        LEOLAND_ADMIN_EMAIL=EMAIL,
        LEOLAND_ALLOWED_EMAILS={
            "jon@jon-trading.com",
            "leo.green@student.cga.school",
        },
    )
    def test_wrong_issuer_is_rejected(self):
        with self._patched_jwk_client():
            response = self.client.get(
                "/play/",
                HTTP_CF_ACCESS_JWT_ASSERTION=self._token(
                    issuer="https://example.invalid"
                ),
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/")

    @override_settings(
        DEBUG=False,
        CLOUDFLARE_ACCESS_TEAM_DOMAIN=TEAM,
        CLOUDFLARE_ACCESS_AUD=AUD,
        LEOLAND_ADMIN_EMAIL=EMAIL,
        LEOLAND_ALLOWED_EMAILS={
            "jon@jon-trading.com",
            "leo.green@student.cga.school",
        },
    )
    def test_expired_assertion_is_rejected(self):
        with self._patched_jwk_client():
            response = self.client.get(
                "/play/",
                HTTP_CF_ACCESS_JWT_ASSERTION=self._token(
                    expires_in=-60
                ),
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/")

    @override_settings(
        DEBUG=False,
        CLOUDFLARE_ACCESS_TEAM_DOMAIN=TEAM,
        CLOUDFLARE_ACCESS_AUD=AUD,
        LEOLAND_ADMIN_EMAIL=EMAIL,
        LEOLAND_ALLOWED_EMAILS={
            "jon@jon-trading.com",
            "leo.green@student.cga.school",
        },
    )
    def test_forged_signature_is_rejected(self):
        with self._patched_jwk_client():
            response = self.client.get(
                "/play/",
                HTTP_CF_ACCESS_JWT_ASSERTION=self._token(
                    signing_key=self.other_private_key
                ),
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/")

    @override_settings(
        DEBUG=False,
        CLOUDFLARE_ACCESS_TEAM_DOMAIN=TEAM,
        CLOUDFLARE_ACCESS_AUD=AUD,
        LEOLAND_ADMIN_EMAIL=EMAIL,
        LEOLAND_ALLOWED_EMAILS={
            "jon@jon-trading.com",
            "leo.green@student.cga.school",
        },
    )
    def test_other_valid_access_identity_is_rejected(self):
        with self._patched_jwk_client():
            response = self.client.get(
                "/play/",
                HTTP_CF_ACCESS_JWT_ASSERTION=self._token(
                    email="someone@example.com"
                ),
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/")
        self.assertFalse(
            get_user_model().objects.filter(
                email="someone@example.com"
            ).exists()
        )
