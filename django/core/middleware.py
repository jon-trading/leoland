import logging

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger(__name__)


class CloudflareAccessMiddleware(MiddlewareMixin):
    """
    Authenticate production requests only from a validated Cloudflare Access JWT.

    DEBUG mode retains the explicit ?as_user= development convenience.
    Header names or email values alone are never authentication evidence.
    """

    def _access_email(self, request):
        token = request.META.get("HTTP_CF_ACCESS_JWT_ASSERTION")
        team_domain = settings.CLOUDFLARE_ACCESS_TEAM_DOMAIN
        audience = settings.CLOUDFLARE_ACCESS_AUD

        if not token or not team_domain or not audience:
            return None

        issuer = f"https://{team_domain}"
        certs_url = f"{issuer}/cdn-cgi/access/certs"

        try:
            signing_key = jwt.PyJWKClient(certs_url).get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=audience,
                issuer=issuer,
                options={
                    "require": ["exp", "iat", "aud"],
                },
            )
        except jwt.PyJWTError as exc:
            logger.warning(
                "Rejected invalid Cloudflare Access assertion: %s",
                type(exc).__name__,
            )
            return None

        email = claims.get("email")
        if not isinstance(email, str) or "@" not in email:
            return None

        email = email.strip().lower()

        allowed_emails = settings.LEOLAND_ALLOWED_EMAILS
        if not allowed_emails or email not in allowed_emails:
            logger.warning("Rejected Cloudflare Access identity not allowed by LeoLand")
            return None

        return email

    def process_request(self, request):
        email = None

        if settings.DEBUG:
            email = request.GET.get("as_user")

            if email and "as_user" in request.GET:
                request.session["as_user"] = email
            elif not email:
                email = request.session.get("as_user")

        else:
            email = self._access_email(request)

        if not email:
            # /login/ is deliberately unavailable in production; allow its
            # view to return the existing 404 rather than redirecting to itself.
            if request.path == "/login/":
                return None

            # Only deliberately public bootstrap/static resources bypass
            # application authentication. API and admin routes fail closed.
            public_path = (
                request.path == "/manifest.json"
                or request.path.startswith("/static/")
            )

            if public_path:
                return None

            if request.path.startswith("/api/"):
                from django.http import JsonResponse
                return JsonResponse(
                    {"detail": "authentication_required"},
                    status=401,
                )

            return redirect("/login/")

        User = get_user_model()
        username = email.split("@")[0][:150]

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "username": username,
                "is_active": True,
            },
        )

        if created or not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])

        # Administrator privilege is an application decision, separate from
        # Cloudflare's decision to admit the user through Access.
        admin_email = settings.LEOLAND_ADMIN_EMAIL
        should_be_admin = bool(admin_email and email == admin_email)

        if user.is_staff != should_be_admin or user.is_superuser != should_be_admin:
            user.is_staff = should_be_admin
            user.is_superuser = should_be_admin
            user.save(update_fields=["is_staff", "is_superuser"])

        user.backend = "django.contrib.auth.backends.ModelBackend"
        login(request, user)

        request.META["REMOTE_USER"] = email
        request.META["HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL"] = email

        return None
