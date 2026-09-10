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
