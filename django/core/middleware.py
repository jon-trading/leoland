import logging
from django.contrib.auth import get_user_model, login
from django.conf import settings
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger(__name__)

class CloudflareAccessMiddleware(MiddlewareMixin):
    """
    Trust Cloudflare Access headers for authentication.
    Expects CF to be configured as an Access Application in front of this service.
    Headers like Cf-Access-Authenticated-User-Email will be present for authenticated users.
    """
    def process_request(self, request):
        email = request.GET.get('as_user') if settings.DEBUG else None
        # Production fails closed until a real Cloudflare Access assertion
        # is validated. Header names alone are not authentication evidence.
        if settings.DEBUG and not email:
            email = (
                request.META.get('HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL')
                or request.META.get('CF_ACCESS_AUTHENTICATED_USER_EMAIL')
                or request.META.get('HTTP_X_FORWARDED_EMAIL')
            )
        # Persist chosen user (from ?as_user) in session so subpage links don't lose it
        if settings.DEBUG and email and 'as_user' in request.GET:
            request.session['as_user'] = email
        if settings.DEBUG and not email:
            email = request.session.get('as_user')
        if not email:
            # No email from header/param/session - redirect to chooser
            if request.path not in ('/login/', '/manifest.json') and not request.path.startswith('/static/') and not request.path.startswith('/admin/') and not request.path.startswith('/api/'):
                from django.shortcuts import redirect
                return redirect('/login/')
        if email:
            User = get_user_model()
            username = email.split('@')[0][:150]
            user, created = User.objects.get_or_create(
                email=email,
                defaults={'username': username, 'is_active': True}
            )
            if created or not user.is_active:
                user.is_active = True
                user.save()

            # Special case for Leo (and CGA students if wanted)
            if email == 'leo.green@student.cga.school':
                if not user.is_staff or not user.is_superuser:
                    user.is_staff = True
                    user.is_superuser = True
                    user.save()
                    logger.info(f"Promoted {email} to superuser/staff via CF Access")

            # Support for jon (the maintainer) on direct access or PWA
            if email == 'jon@jon-trading.com':
                if not user.is_staff or not user.is_superuser:
                    user.is_staff = True
                    user.is_superuser = True
                    user.save()
                    logger.info(f"Promoted {email} to superuser/staff")

            # Attach and login the user so admin and views see them as authenticated
            user.backend = 'django.contrib.auth.backends.ModelBackend'
            login(request, user)
            request.META['REMOTE_USER'] = email  # for reference
            # Set the CF header for consistency in views that read it directly
            request.META['HTTP_CF_ACCESS_AUTHENTICATED_USER_EMAIL'] = email

        return None
